"""业务数据检索 - 调用数据库查询酒店、景区、订单等"""

from __future__ import annotations

from app.database import async_fetch_all, async_fetch_one


class BusinessDataRetriever:
    """业务数据检索器"""

    async def query_hotels(
        self, area: str = "", star: int | None = None
    ) -> list[dict]:
        """查询酒店信息

        Args:
            area: 地区名称（模糊匹配地区名）
            star: 星级筛选（3/4/5）
        """
        conditions: list[str] = ["h.status_code = 'active'"]
        params: list = []

        if area:
            conditions.append("a.area_name LIKE %s")
            params.append(f"%{area}%")

        if star is not None:
            conditions.append("h.star_rating_code = %s")
            params.append(str(star))

        where = " AND ".join(conditions)
        sql = f"""
            SELECT
                h.id, h.hotel_code, h.hotel_name, h.hotel_type_code,
                h.star_rating_code, h.address, h.summary,
                h.check_in_time, h.check_out_time, h.contact_phone,
                a.area_name
            FROM hotels h
            JOIN areas a ON h.area_id = a.id
            WHERE {where}
            ORDER BY h.star_rating_code DESC
            LIMIT 20
        """
        rows = await async_fetch_all(sql, params if params else None)

        # 将 time 对象转为字符串，方便 JSON 序列化
        for row in rows:
            if row.get("check_in_time") is not None:
                row["check_in_time"] = str(row["check_in_time"])
            if row.get("check_out_time") is not None:
                row["check_out_time"] = str(row["check_out_time"])
        return rows

    async def query_scenic_spots(
        self, area: str = "", spot_type: str = ""
    ) -> list[dict]:
        """查询景区信息

        Args:
            area: 地区名称
            spot_type: 景区类型（theme_park / museum / mountain 等）
        """
        conditions: list[str] = ["s.status_code = 'active'"]
        params: list = []

        if area:
            conditions.append("a.area_name LIKE %s")
            params.append(f"%{area}%")

        if spot_type:
            conditions.append("s.scenic_type_code = %s")
            params.append(spot_type)

        where = " AND ".join(conditions)
        sql = f"""
            SELECT
                s.id, s.scenic_code, s.scenic_name, s.scenic_type_code,
                s.rating_code, s.address, s.summary,
                s.open_time, s.close_time,
                a.area_name
            FROM scenic_spots s
            JOIN areas a ON s.area_id = a.id
            WHERE {where}
            ORDER BY s.rating_code DESC
            LIMIT 20
        """
        rows = await async_fetch_all(sql, params if params else None)

        for row in rows:
            if row.get("open_time") is not None:
                row["open_time"] = str(row["open_time"])
            if row.get("close_time") is not None:
                row["close_time"] = str(row["close_time"])
        return rows

    async def query_order(self, order_no: str) -> dict | None:
        """查询订单信息（含订单明细）

        Args:
            order_no: 订单号
        """
        order = await async_fetch_one(
            """
            SELECT
                o.id, o.order_no, o.order_type_code, o.status_code,
                o.currency_code, o.goods_amount, o.payable_amount,
                o.paid_amount, o.paid_at, o.created_at,
                u.nickname AS user_nickname
            FROM orders o
            JOIN users u ON o.user_id = u.id
            WHERE o.order_no = %s
            """,
            (order_no,),
        )
        if order is None:
            return None

        # 序列化 datetime
        for key in ("paid_at", "created_at"):
            if order.get(key) is not None:
                order[key] = str(order[key])

        items = await async_fetch_all(
            """
            SELECT
                oi.id, oi.product_type_code, oi.product_name,
                oi.sale_amount, oi.status_code,
                oi.travel_time, oi.travel_end_time
            FROM order_items oi
            JOIN orders o ON oi.order_id = o.id
            WHERE o.order_no = %s
            """,
            (order_no,),
        )
        for item in items:
            for key in ("travel_time", "travel_end_time"):
                if item.get(key) is not None:
                    item[key] = str(item[key])

        order["items"] = items
        return order

    async def query_trip_info(self, order_no: str) -> dict | None:
        """查询订单关联的出行信息（时间、目的地等）

        Args:
            order_no: 订单号
        """
        order = await async_fetch_one(
            "SELECT id, order_no, order_type_code FROM orders WHERE order_no = %s",
            (order_no,),
        )
        if order is None:
            return None

        items = await async_fetch_all(
            """
            SELECT
                oi.product_type_code, oi.product_name,
                oi.travel_time, oi.travel_end_time,
                oi.status_code
            FROM order_items oi
            WHERE oi.order_id = %s
            ORDER BY oi.travel_time
            """,
            (order["id"],),
        )

        if not items:
            return None

        trip_info: dict = {
            "order_no": order_no,
            "order_type": order["order_type_code"],
            "schedules": [],
        }

        for item in items:
            schedule: dict = {
                "product_type": item["product_type_code"],
                "product_name": item["product_name"],
                "status": item["status_code"],
            }
            if item.get("travel_time") is not None:
                schedule["travel_time"] = str(item["travel_time"])
            if item.get("travel_end_time") is not None:
                schedule["travel_end_time"] = str(item["travel_end_time"])

            # 如果是交通类订单，尝试查出发/到达信息
            if item["product_type_code"] in ("flight_cabin", "train_seat", "bus_seat"):
                extra = await self._get_transport_detail(
                    order["id"], item["product_type_code"]
                )
                if extra:
                    schedule.update(extra)

            trip_info["schedules"].append(schedule)

        return trip_info

    async def _get_transport_detail(
        self, order_id: int, product_type: str
    ) -> dict | None:
        """获取交通类订单的出发/到达详情"""
        if product_type == "flight_cabin":
            row = await async_fetch_one(
                """
                SELECT
                    fr.flight_no, fr.duration_minutes,
                    dh.hub_name AS departure_hub, ah.hub_name AS arrival_hub,
                    da.area_name AS departure_city, aa.area_name AS arrival_city,
                    fd.departure_time, fd.arrival_time
                FROM order_items oi
                JOIN flight_cabin_inventory fci ON oi.product_id = fci.id
                JOIN flight_departures fd ON fci.flight_departure_id = fd.id
                JOIN flight_routes fr ON fd.flight_route_id = fr.id
                JOIN transport_hubs dh ON fr.departure_hub_id = dh.id
                JOIN transport_hubs ah ON fr.arrival_hub_id = ah.id
                JOIN areas da ON fr.departure_area_id = da.id
                JOIN areas aa ON fr.arrival_area_id = aa.id
                WHERE oi.order_id = %s AND oi.product_type_code = 'flight_cabin'
                LIMIT 1
                """,
                (order_id,),
            )
        elif product_type == "train_seat":
            row = await async_fetch_one(
                """
                SELECT
                    tr.train_no, tr.duration_minutes,
                    dh.hub_name AS departure_hub, ah.hub_name AS arrival_hub,
                    da.area_name AS departure_city, aa.area_name AS arrival_city,
                    td.departure_time, td.arrival_time
                FROM order_items oi
                JOIN train_seat_inventory tsi ON oi.product_id = tsi.id
                JOIN train_departures td ON tsi.train_departure_id = td.id
                JOIN train_routes tr ON td.train_route_id = tr.id
                JOIN transport_hubs dh ON tr.departure_hub_id = dh.id
                JOIN transport_hubs ah ON tr.arrival_hub_id = ah.id
                JOIN areas da ON tr.departure_area_id = da.id
                JOIN areas aa ON tr.arrival_area_id = aa.id
                WHERE oi.order_id = %s AND oi.product_type_code = 'train_seat'
                LIMIT 1
                """,
                (order_id,),
            )
        else:
            return None

        if row is None:
            return None

        result = dict(row)
        for key in ("departure_time", "arrival_time"):
            if result.get(key) is not None:
                result[key] = str(result[key])
        return result

    async def query_flights(
        self, departure: str, arrival: str, date: str = ""
    ) -> list[dict]:
        """查询航班信息

        Args:
            departure: 出发城市名
            arrival: 到达城市名
            date: 出发日期（YYYY-MM-DD），为空则查最近可用
        """
        conditions: list[str] = ["fr.status_code = 'active'"]
        params: list = [f"%{departure}%", f"%{arrival}%"]

        if date:
            conditions.append("DATE(fd.departure_time) = %s")
            params.append(date)

        where = " AND ".join(conditions)
        sql = f"""
            SELECT
                fr.flight_no, fr.duration_minutes,
                dh.hub_name AS departure_hub, ah.hub_name AS arrival_hub,
                da.area_name AS departure_city, aa.area_name AS arrival_city,
                fd.departure_time, fd.arrival_time,
                fd.departure_instance_code,
                fci.cabin_class_code, fci.sale_price_amount,
                fci.available_inventory
            FROM flight_routes fr
            JOIN flight_departures fd ON fr.id = fd.flight_route_id
            JOIN flight_cabin_inventory fci ON fd.id = fci.flight_departure_id
            JOIN transport_hubs dh ON fr.departure_hub_id = dh.id
            JOIN transport_hubs ah ON fr.arrival_hub_id = ah.id
            JOIN areas da ON fr.departure_area_id = da.id
            JOIN areas aa ON fr.arrival_area_id = aa.id
            WHERE {where}
              AND da.area_name LIKE %s AND aa.area_name LIKE %s
              AND fd.status_code = 'scheduled'
              AND fci.available_inventory > 0
            ORDER BY fd.departure_time
            LIMIT 30
        """
        rows = await async_fetch_all(sql, params)
        for row in rows:
            for key in ("departure_time", "arrival_time"):
                if row.get(key) is not None:
                    row[key] = str(row[key])
            if row.get("sale_price_amount") is not None:
                row["sale_price_amount"] = float(row["sale_price_amount"])
        return rows

    async def query_trains(
        self, departure: str, arrival: str, date: str = ""
    ) -> list[dict]:
        """查询火车信息

        Args:
            departure: 出发城市名
            arrival: 到达城市名
            date: 出发日期（YYYY-MM-DD），为空则查最近可用
        """
        conditions: list[str] = ["tr.status_code = 'active'"]
        params: list = [f"%{departure}%", f"%{arrival}%"]

        if date:
            conditions.append("DATE(td.departure_time) = %s")
            params.append(date)

        where = " AND ".join(conditions)
        sql = f"""
            SELECT
                tr.train_no, tr.duration_minutes,
                dh.hub_name AS departure_hub, ah.hub_name AS arrival_hub,
                da.area_name AS departure_city, aa.area_name AS arrival_city,
                td.departure_time, td.arrival_time,
                td.departure_instance_code,
                tsi.seat_class_code, tsi.sale_price_amount,
                tsi.available_inventory
            FROM train_routes tr
            JOIN train_departures td ON tr.id = td.train_route_id
            JOIN train_seat_inventory tsi ON td.id = tsi.train_departure_id
            JOIN transport_hubs dh ON tr.departure_hub_id = dh.id
            JOIN transport_hubs ah ON tr.arrival_hub_id = ah.id
            JOIN areas da ON tr.departure_area_id = da.id
            JOIN areas aa ON tr.arrival_area_id = aa.id
            WHERE {where}
              AND da.area_name LIKE %s AND aa.area_name LIKE %s
              AND td.status_code = 'scheduled'
              AND tsi.available_inventory > 0
            ORDER BY td.departure_time
            LIMIT 30
        """
        rows = await async_fetch_all(sql, params)
        for row in rows:
            for key in ("departure_time", "arrival_time"):
                if row.get(key) is not None:
                    row[key] = str(row[key])
            if row.get("sale_price_amount") is not None:
                row["sale_price_amount"] = float(row["sale_price_amount"])
        return rows
