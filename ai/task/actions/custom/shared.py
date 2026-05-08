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


async def fetch_trains(departure: str, arrival: str, date: str = "") -> list[dict]:
    try:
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
