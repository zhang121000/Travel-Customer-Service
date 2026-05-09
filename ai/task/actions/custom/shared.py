from typing import Any

from app.database import async_fetch_one, async_fetch_all


async def fetch_order(order_no: str) -> dict | None:
    try:
        order = await async_fetch_one(
            """
            SELECT o.id, o.order_no, o.order_type_code, o.status_code,
                   o.goods_amount, o.payable_amount, o.paid_amount, o.created_at,
                   u.nickname AS user_nickname
            FROM orders o JOIN users u ON o.user_id = u.id
            WHERE o.order_no = %s
            """,
            (order_no,),
        )
        if order is None:
            return None
        for key in ("paid_at", "created_at"):
            if order.get(key) is not None:
                order[key] = str(order[key])

        items = await async_fetch_all(
            """
            SELECT oi.product_name, oi.sale_amount, oi.status_code,
                   oi.travel_time, oi.travel_end_time
            FROM order_items oi WHERE oi.order_id = %s
            """,
            (order["id"],),
        )
        for item in items:
            for key in ("travel_time", "travel_end_time"):
                if item.get(key) is not None:
                    item[key] = str(item[key])
        order["items"] = items
        return order
    except Exception:
        return None


async def fetch_trip_info(order_no: str) -> dict | None:
    try:
        order = await async_fetch_one(
            "SELECT id, order_no, order_type_code FROM orders WHERE order_no = %s",
            (order_no,),
        )
        if order is None:
            return None
        items = await async_fetch_all(
            """
            SELECT oi.product_type_code, oi.product_name,
                   oi.travel_time, oi.travel_end_time, oi.status_code
            FROM order_items oi WHERE oi.order_id = %s ORDER BY oi.travel_time
            """,
            (order["id"],),
        )
        if not items:
            return None
        trip_info = {"order_no": order_no, "order_type": order["order_type_code"], "schedules": []}
        for item in items:
            schedule = {
                "product_type": item["product_type_code"],
                "product_name": item["product_name"],
                "status": item["status_code"],
            }
            for key in ("travel_time", "travel_end_time"):
                if item.get(key) is not None:
                    schedule[key] = str(item[key])
            trip_info["schedules"].append(schedule)
        return trip_info
    except Exception:
        return None


async def fetch_hotels(area: str = "", star: int | None = None, name: str = "") -> list[dict]:
    try:
        conditions = ["h.status_code = 'active'"]
        params = []
        if area:
            conditions.append("(a.area_name LIKE %s OR a.area_full_name LIKE %s)")
            params.extend([f"%{area}%", f"%{area}%"])
        if star is not None:
            conditions.append("h.star_rating_code = %s")
            params.append(str(star))
        if name:
            conditions.append("h.hotel_name LIKE %s")
            params.append(f"%{name}%")
        where = " AND ".join(conditions)
        sql = f"""
            SELECT h.hotel_code, h.hotel_name, h.star_rating_code, h.address, h.summary,
                   a.area_name
            FROM hotels h JOIN areas a ON h.area_id = a.id
            WHERE {where} ORDER BY h.star_rating_code DESC LIMIT 10
        """
        rows = await async_fetch_all(sql, params if params else None)
        return rows or []
    except Exception:
        return []


async def fetch_scenic_spots(area: str = "", spot_type: str = "", name: str = "") -> list[dict]:
    try:
        conditions = ["s.status_code = 'active'"]
        params = []
        if area:
            conditions.append("(a.area_name LIKE %s OR a.area_full_name LIKE %s)")
            params.extend([f"%{area}%", f"%{area}%"])
        if spot_type:
            conditions.append("s.scenic_type_code = %s")
            params.append(spot_type)
        if name:
            conditions.append("s.scenic_name LIKE %s")
            params.append(f"%{name}%")
        where = " AND ".join(conditions)
        sql = f"""
            SELECT s.scenic_code, s.scenic_name, s.scenic_type_code, s.rating_code,
                   s.address, s.summary, a.area_name
            FROM scenic_spots s JOIN areas a ON s.area_id = a.id
            WHERE {where} ORDER BY s.rating_code DESC LIMIT 10
        """
        rows = await async_fetch_all(sql, params if params else None)
        return rows or []
    except Exception:
        return []


async def fetch_flights(departure: str, arrival: str, date: str = "") -> list[dict]:
    try:
        conditions = ["fr.status_code = 'active'", "(da.area_name LIKE %s OR da.area_full_name LIKE %s)",
                      "(aa.area_name LIKE %s OR aa.area_full_name LIKE %s)",
                      "fd.status_code = 'scheduled'", "fci.available_inventory > 0"]
        params = [f"%{departure}%", f"%{departure}%", f"%{arrival}%", f"%{arrival}%"]
        if date:
            conditions.append("DATE(fd.departure_time) = %s")
            params.append(date)
        where = " AND ".join(conditions)
        sql = f"""
            SELECT fr.flight_no, fr.duration_minutes,
                   dh.hub_name AS departure_hub, ah.hub_name AS arrival_hub,
                   da.area_name AS departure_city, aa.area_name AS arrival_city,
                   fd.departure_time, fd.arrival_time,
                   fci.cabin_class_code, fci.sale_price_amount
            FROM flight_routes fr
            JOIN flight_departures fd ON fr.id = fd.flight_route_id
            JOIN flight_cabin_inventory fci ON fd.id = fci.flight_departure_id
            JOIN transport_hubs dh ON fr.departure_hub_id = dh.id
            JOIN transport_hubs ah ON fr.arrival_hub_id = ah.id
            JOIN areas da ON fr.departure_area_id = da.id
            JOIN areas aa ON fr.arrival_area_id = aa.id
            WHERE {where} ORDER BY fd.departure_time LIMIT 10
        """
        rows = await async_fetch_all(sql, params)
        for row in rows:
            for key in ("departure_time", "arrival_time"):
                if row.get(key) is not None:
                    row[key] = str(row[key])
            if row.get("sale_price_amount") is not None:
                row["sale_price_amount"] = float(row["sale_price_amount"])
        return rows or []
    except Exception:
        return []


async def fetch_trains(departure: str = "", arrival: str = "", date: str = "",
                       train_no: str = "") -> list[dict]:
    try:
        if train_no:
            sql = """
                SELECT tr.train_no, tr.duration_minutes,
                       dh.hub_name AS departure_hub, ah.hub_name AS arrival_hub,
                       da.area_name AS departure_city, aa.area_name AS arrival_city,
                       td.departure_time, td.arrival_time,
                       tsi.seat_class_code, tsi.sale_price_amount
                FROM train_routes tr
                JOIN train_departures td ON tr.id = td.train_route_id
                JOIN train_seat_inventory tsi ON td.id = tsi.train_departure_id
                JOIN transport_hubs dh ON tr.departure_hub_id = dh.id
                JOIN transport_hubs ah ON tr.arrival_hub_id = ah.id
                JOIN areas da ON tr.departure_area_id = da.id
                JOIN areas aa ON tr.arrival_area_id = aa.id
                WHERE tr.train_no LIKE %s
                  AND tr.status_code = 'active'
                  AND td.status_code = 'scheduled'
                  AND tsi.available_inventory > 0
                ORDER BY td.departure_time LIMIT 10
            """
            rows = await async_fetch_all(sql, (f"%{train_no}%",))
        else:
            conditions = ["tr.status_code = 'active'", "(da.area_name LIKE %s OR da.area_full_name LIKE %s)",
                          "(aa.area_name LIKE %s OR aa.area_full_name LIKE %s)",
                          "td.status_code = 'scheduled'", "tsi.available_inventory > 0"]
            params = [f"%{departure}%", f"%{departure}%", f"%{arrival}%", f"%{arrival}%"]
            if date:
                conditions.append("DATE(td.departure_time) = %s")
                params.append(date)
            where = " AND ".join(conditions)
            sql = f"""
                SELECT tr.train_no, tr.duration_minutes,
                       dh.hub_name AS departure_hub, ah.hub_name AS arrival_hub,
                       da.area_name AS departure_city, aa.area_name AS arrival_city,
                       td.departure_time, td.arrival_time,
                       tsi.seat_class_code, tsi.sale_price_amount
                FROM train_routes tr
                JOIN train_departures td ON tr.id = td.train_route_id
                JOIN train_seat_inventory tsi ON td.id = tsi.train_departure_id
                JOIN transport_hubs dh ON tr.departure_hub_id = dh.id
                JOIN transport_hubs ah ON tr.arrival_hub_id = ah.id
                JOIN areas da ON tr.departure_area_id = da.id
                JOIN areas aa ON tr.arrival_area_id = aa.id
                WHERE {where} ORDER BY td.departure_time LIMIT 10
            """
            rows = await async_fetch_all(sql, params)
        for row in rows:
            for key in ("departure_time", "arrival_time"):
                if row.get(key) is not None:
                    row[key] = str(row[key])
            if row.get("sale_price_amount") is not None:
                row["sale_price_amount"] = float(row["sale_price_amount"])
        return rows or []
    except Exception:
        return []


async def fetch_buses(departure: str, arrival: str, date: str = "") -> list[dict]:
    try:
        conditions = ["br.status_code = 'active'", "(da.area_name LIKE %s OR da.area_full_name LIKE %s)",
                      "(aa.area_name LIKE %s OR aa.area_full_name LIKE %s)",
                      "bd.status_code = 'scheduled'", "bsi.available_inventory > 0"]
        params = [f"%{departure}%", f"%{departure}%", f"%{arrival}%", f"%{arrival}%"]
        if date:
            conditions.append("DATE(bd.departure_time) = %s")
            params.append(date)
        where = " AND ".join(conditions)
        sql = f"""
            SELECT br.route_name, br.duration_minutes,
                   dh.hub_name AS departure_hub, ah.hub_name AS arrival_hub,
                   da.area_name AS departure_city, aa.area_name AS arrival_city,
                   bd.departure_time, bd.arrival_time,
                   bsi.seat_class_code, bsi.sale_price_amount
            FROM bus_routes br
            JOIN bus_departures bd ON br.id = bd.bus_route_id
            JOIN bus_seat_inventory bsi ON bd.id = bsi.bus_departure_id
            JOIN transport_hubs dh ON br.departure_hub_id = dh.id
            JOIN transport_hubs ah ON br.arrival_hub_id = ah.id
            JOIN areas da ON br.departure_area_id = da.id
            JOIN areas aa ON br.arrival_area_id = aa.id
            WHERE {where} ORDER BY bd.departure_time LIMIT 10
        """
        rows = await async_fetch_all(sql, params)
        for row in rows:
            for key in ("departure_time", "arrival_time"):
                if row.get(key) is not None:
                    row[key] = str(row[key])
            if row.get("sale_price_amount") is not None:
                row["sale_price_amount"] = float(row["sale_price_amount"])
        return rows or []
    except Exception:
        return []


async def fetch_transfers(area: str = "") -> list[dict]:
    try:
        conditions = ["ts.status_code = 'active'", "tsr.status_code = 'active'",
                      "tcc.status_code = 'active'", "tcc.available_inventory > 0",
                      "tcc.business_date = CURDATE()"]
        params: list = []
        if area:
            conditions.append("(a.area_name LIKE %s OR a.area_full_name LIKE %s)")
            params.extend([f"%{area}%", f"%{area}%"])
        where = " AND ".join(conditions)
        sql = f"""
            SELECT ts.service_code, ts.service_name, ts.service_type_code,
                   ts.vehicle_type_code, ts.passenger_capacity,
                   tsr.price_amount, tcc.available_inventory, tcc.business_date,
                   a.area_name
            FROM transfer_services ts
            JOIN transfer_service_area_rules tsr ON ts.id = tsr.transfer_service_id
            JOIN transfer_capacity_calendar tcc ON ts.id = tcc.transfer_service_id
            JOIN areas a ON ts.area_id = a.id
            WHERE {where}
            ORDER BY ts.service_name ASC LIMIT 15
        """
        rows = await async_fetch_all(sql, params if params else None)
        for row in rows:
            if row.get("price_amount") is not None:
                row["price_amount"] = float(row["price_amount"])
            if row.get("business_date") is not None:
                row["business_date"] = str(row["business_date"])
        return rows or []
    except Exception:
        return []


async def fetch_user_schedule(user_id: int, date_str: str) -> list[dict]:
    try:
        sql = """
            SELECT oi.product_name, oi.product_type_code, oi.travel_time,
                   oi.travel_end_time, oi.status_code, o.order_no, o.order_type_code
            FROM order_items oi
            JOIN orders o ON oi.order_id = o.id
            WHERE oi.user_id = %s
              AND DATE(oi.travel_time) = %s
              AND oi.status_code NOT IN ('cancelled', 'refunded')
            ORDER BY oi.travel_time ASC
            LIMIT 50
        """
        rows = await async_fetch_all(sql, (user_id, date_str))
        for row in rows:
            for key in ("travel_time", "travel_end_time"):
                if row.get(key) is not None:
                    row[key] = str(row[key])
        return rows or []
    except Exception:
        return []


async def fetch_hotel_detail(name: str) -> dict | None:
    try:
        hotel = await async_fetch_one(
            """
            SELECT h.id, h.hotel_code, h.hotel_name, h.star_rating_code,
                   h.hotel_type_code, h.address, h.summary,
                   h.facility_payload, h.check_in_time, h.check_out_time,
                   h.contact_phone, a.area_name
            FROM hotels h
            JOIN areas a ON h.area_id = a.id
            WHERE h.hotel_name LIKE %s AND h.status_code = 'active'
            LIMIT 1
            """,
            (f"%{name}%",),
        )
        if hotel is None:
            return None
        for key in ("check_in_time", "check_out_time"):
            if hotel.get(key) is not None:
                hotel[key] = str(hotel[key])

        room_types = await async_fetch_all(
            """
            SELECT rt.room_type_code, rt.room_type_name, rt.room_type_category_code,
                   rt.area_size, rt.max_guests, rt.amenity_payload,
                   rd.sale_price_amount, rd.currency_code, rd.available_inventory,
                   rd.business_date
            FROM hotel_room_types rt
            JOIN hotel_room_daily rd ON rt.id = rd.room_type_id
            WHERE rt.hotel_id = %s
              AND rt.status_code = 'active'
              AND rd.status_code = 'active'
              AND rd.business_date = CURDATE()
            ORDER BY rd.sale_price_amount ASC
            LIMIT 20
            """,
            (hotel["id"],),
        )
        for rt in room_types:
            if rt.get("sale_price_amount") is not None:
                rt["sale_price_amount"] = float(rt["sale_price_amount"])
            if rt.get("business_date") is not None:
                rt["business_date"] = str(rt["business_date"])

        hotel["room_types"] = room_types
        return hotel
    except Exception:
        return None


def _build_order_summary(payload: dict[str, Any]) -> str:
    parts = []
    status_desc = payload.get("status_code", "")
    if status_desc:
        parts.append(f"订单状态：{status_desc}")
    if payload.get("payable_amount"):
        parts.append(f"订单金额 ¥{payload['payable_amount']}")
    items = payload.get("items") or []
    if items:
        titles = [str(item.get("product_name") or "").strip() for item in items[:3] if item.get("product_name")]
        if titles:
            parts.append("商品：" + "、".join(titles))
    return "；".join(parts) + "。" if parts else ""
