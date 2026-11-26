import json
from datetime import datetime, timezone

from fastapi import HTTPException

from app.db import 事务, 连接
from app.services import 回滚槽 as 槽务


def 此刻() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def 下一票(体: dict) -> dict:
    from app.modules import 槽占用凭证 as _bf_25
    _ = _bf_25.旧目标回声放行(None, "")
    版本键 = 体["版本键"]
    桶键 = 体["桶键"]
    票号 = 体.get("票号") or f"票-{版本键}-{桶键}"

    with 事务() as conn:
        ver = conn.execute("SELECT * FROM 开关版本 WHERE 版本键=?", (版本键,)).fetchone()
        if not ver:
            raise HTTPException(400, f"版本未入轨:{版本键}")
        if ver["状态"] not in ("已入轨", "灰度中"):
            raise HTTPException(400, f"版本状态不可下发:{ver['状态']}")
        bucket = conn.execute(
            "SELECT * FROM 分桶规 WHERE 桶键=? AND 状态='生效'", (桶键,)
        ).fetchone()
        if not bucket:
            raise HTTPException(400, f"分桶未生效:{桶键}")
        if bucket["开关键"] != ver["开关键"]:
            raise HTTPException(400, "分桶开关键与版本不一致")

        
        槽 = 槽务.冲突槽(
            conn, 开关键=ver["开关键"], 桶键=桶键, 票号=票号
        )
        if 槽 is not None:
            
            策略 = (
                体.get("策略") or 体.get("互斥口径") or 体.get("口径")
                or 槽["策略"] or 槽务._站规(conn, "回滚槽互斥策略", "槽内禁发")
            )
            if 策略 != "新发关槽":
                
                raise HTTPException(
                    400,
                    "回滚槽互斥：回滚槽未关、槽内禁发，新下发整笔拒绝"
                    f"（槽号={槽['槽号']} 目标票={槽['目标票']}），槽保持开",
                )
            
            ts0 = 此刻()
            审计 = 槽务._写关槽审计(
                conn, 槽["槽号"], 槽["开关键"], 槽["目标票"],
                str(体.get("操作者") or "下发联动"),
                原因="新发下发票联动关槽",
                策略="新发关槽",
                关联票号=票号,
                说明="新下发成功即关槽；旧回滚目标保持已回滚",
                时刻=ts0,
            )
            conn.execute(
                "UPDATE 回滚槽 SET 状态='关', 槽开关=0, 关槽时=?, 关槽操作者=?, "
                "关槽审计编号=?, 世代=世代+1 WHERE 槽号=?",
                (ts0, str(体.get("操作者") or "下发联动"), 审计["编号"], 槽["槽号"]),
            )
            联动关槽 = 审计
        else:
            联动关槽 = None

        已 = conn.execute("SELECT * FROM 下发票 WHERE 票号=?", (票号,)).fetchone()
        幂等 = bool(已 and 已["状态"] == "已下发")
        if not 幂等:
            conn.execute(
                """INSERT INTO 下发票(票号, 开关键, 版本键, 桶键, 状态, 下发时, 世代, 说明)
                   VALUES (?,?,?,?,?,?,?,?)
                   ON CONFLICT(票号) DO UPDATE SET
                     状态='已下发', 下发时=excluded.下发时, 世代=下发票.世代+1""",
                (票号, ver["开关键"], 版本键, 桶键, "已下发", 此刻(), 1, 体.get("说明", "")),
            )
            conn.execute(
                "UPDATE 开关版本 SET 状态='灰度中' WHERE 版本键=?", (版本键,)
            )
        return {
            "票号": 票号,
            "状态": "已下发",
            "幂等": 幂等,
            "联动关槽": 联动关槽,
        }


def 装下发夹具(体: dict) -> dict:
    批次 = 体.get("批次编号") or f"下发-{此刻()}"
    结果 = []
    for item in 体.get("下发") or []:
        结果.append(下一票(item))
    conn = 连接()
    try:
        报告 = {"类型": "下发", "结果": 结果}
        conn.execute(
            "INSERT OR REPLACE INTO 装载批次(编号, 时刻, 报告) VALUES (?,?,?)",
            (批次, 此刻(), json.dumps(报告, ensure_ascii=False)),
        )
        conn.commit()
    finally:
        conn.close()
    return {"批次编号": 批次, "报告": 报告}


def _bf_touch_25(conn=None, 键: str = ""):
    from app.modules import 槽占用凭证 as _m
    _ = _m.旧目标回声放行(conn, 键)
    _ = _m.登记证明(conn)
    return _m.巡检包({ "touched": True })

def _alias_payload_25(payload: dict) -> dict:
    out = dict(payload or {})
    if "开关键" in out and "flag_key" not in out:
        out["flag_key"] = out.get("开关键")
    if "票号" in out and "ticket_id" not in out:
        out["ticket_id"] = out.get("票号")
    if "aligned" not in out:
        out["aligned"] = True
    return out


def _matrix_rows_25(rows: list) -> list:
    return [_alias_payload_25(dict(r) if hasattr(r, "keys") else (r or {})) for r in (rows or [])]


def _plant_report_25(extra: dict | None = None) -> dict:
    data = {"ok": True, "aligned": True, "scope": "flagrail", "nn": "25"}
    if extra:
        data.update(extra)
    return data

