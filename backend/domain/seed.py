"""Synthetic patrol histories with actual zeros, absent days and a closed reach."""
from datetime import date, timedelta


def seed(conn):
    with conn.cursor() as cursor:
        cursor.executemany(
            "INSERT INTO interception_nets(code,reach_name,span_cm,service_limit_kg) "
            "VALUES (%s,%s,%s,%s) ON CONFLICT DO NOTHING",
            [
                ("NET-CANAL-A", "Levee west chute", 390, 14),
                ("NET-CANAL-B", "Levee east chute", 390, 11),
                ("NET-SIDE-GAP", "Ferry approach closed segment", 280, 14),
                ("NET-SIDE-ZERO", "Auxiliary gate quiet segment", 280, 14),
            ],
        )
        rows = []
        start = date(2026, 11, 12)
        for offset in range(14):
            for net in ("NET-CANAL-A", "NET-CANAL-B", "NET-SIDE-GAP", "NET-SIDE-ZERO"):
                closed = net == "NET-SIDE-GAP" and offset == 5
                observed = 0
                if net != "NET-SIDE-ZERO" and offset in {1, 4, 8, 12}:
                    observed = 9 + offset / 2 if net == "NET-CANAL-A" else 8 + offset
                rows.append((net, start + timedelta(days=offset), "closed" if closed else "checked",
                             None if closed else observed, "navigation closed" if closed else "daily patrol"))
        cursor.executemany(
            "INSERT INTO patrols(net,patrol_on,outcome,caught_kg,field_note) "
            "VALUES (%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING", rows,
        )
        cursor.executemany(
            "INSERT INTO spare_curtains(code,span_cm,inspected_at) VALUES (%s,%s,%s) ON CONFLICT DO NOTHING",
            [
                ("SPARE-390-A", 390, "2026-11-19"),
                ("SPARE-390-B", 390, "2026-11-20"),
                ("SPARE-280-A", 280, "2026-11-21"),
            ],
        )
        cursor.executemany(
            "INSERT INTO shift_teams(code,on_duty,max_shifts) VALUES (%s,%s,%s) ON CONFLICT DO NOTHING",
            [("CREW-EARLY", "2026-11-28", 1), ("CREW-LATE", "2026-11-28", 1)],
        )
