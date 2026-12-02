"""待跟进处置领域服务：按现场事件定位，避免同名现场串用材料。

一个事件（EV）只对应一处实际巡护现场；事件下的区段各有自己的封控、
复核与现场材料。处置单、材料、评估采用都必须落到同一事件/区段，
历史已办结事件只能回查，不能作为本次补证。
"""
from __future__ import annotations

from copy import deepcopy
from datetime import datetime
from typing import Any

from app.store import store


class FollowUpError(Exception):
    pass


def _now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M")


class FollowUpService:
    MODULE = "follow_up"

    # ── 查询 ──
    def events(self) -> list[dict[str, Any]]:
        return store.rows(self.MODULE)

    def find_event(self, ref: Any) -> dict[str, Any] | None:
        ref_text = str(ref).strip()
        for event in self.events():
            if str(event.get("事件编号")) == ref_text:
                return event
        try:
            event_id = int(ref_text)
        except (TypeError, ValueError):
            return None
        return next((event for event in self.events() if int(event.get("id", 0)) == event_id), None)

    def find_material_anywhere(self, material_id: Any) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
        try:
            wanted = int(material_id)
        except (TypeError, ValueError):
            return None, None
        for event in self.events():
            for material in event.get("现场材料", []):
                if int(material.get("id", 0)) == wanted:
                    return event, material
        return None, None

    def find_order_anywhere(self, order_ref: Any) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
        text = str(order_ref).strip()
        for event in self.events():
            for order in event.get("处置单", []):
                if str(order.get("id")) == text or str(order.get("处置单号")) == text:
                    return event, order
        return None, None

    def summary(self, event: dict[str, Any]) -> dict[str, Any]:
        segments = event.get("区段明细", [])
        pending = [
            f"{segment.get('名称')}：{segment.get('复核')}"
            for segment in segments
            if segment.get("需复核")
        ]
        order = (event.get("处置单") or [None])[0]
        materials = event.get("现场材料", [])
        return {
            "id": event.get("id"),
            "事件": event.get("事件编号"),
            "事件编号": event.get("事件编号"),
            "现场": event.get("现场"),
            "路线名称": event.get("路线名称"),
            "区段": event.get("区段"),
            "状态": event.get("状态"),
            "处置单号": order.get("处置单号") if order else "",
            "可继续办理": bool(
                order and not event.get("历史办结")
                and order.get("提交状态") != "已结束"
            ),
            "已收到材料": sum(
                1 for material in materials if material.get("收到") == "已收到"
            ),
            "待采用材料": sum(
                1 for material in materials
                if material.get("收到") == "已收到"
                and material.get("采用状态") == "待评估采用"
            ),
            "巡护人员": event.get("巡护人员"),
            "巡护记录": event.get("巡护记录"),
            "威胁评估": event.get("威胁评估"),
            "发现情况": event.get("发现情况"),
            "量测摘要": event.get("量测摘要"),
            "历史办结": bool(event.get("历史办结")),
            "待跟进区段": "、".join(pending),
            "区段数": len(segments),
            "材料数": len(event.get("现场材料", [])),
            "报告已更新": bool(event.get("评估采用")),
        }

    def list_events(
        self,
        *,
        keyword: str | None = None,
        status: str | None = None,
        page: int = 1,
        size: int = 20,
    ) -> tuple[list[dict[str, Any]], int]:
        rows = self.events()
        if keyword:
            needle = keyword.casefold()
            rows = [
                event for event in rows
                if needle in str(event.get("路线名称", "")).casefold()
                or needle in str(event.get("现场", "")).casefold()
                or needle in str(event.get("事件编号", "")).casefold()
            ]
        if status:
            rows = [event for event in rows if event.get("状态") == status]
        total = len(rows)
        start = (page - 1) * size
        return [self.summary(event) for event in rows[start:start + size]], total

    def detail(self, event: dict[str, Any]) -> dict[str, Any]:
        data = deepcopy(event)
        order = (data.get("处置单") or [None])[0]
        adoptions = data.get("评估采用", [])
        data["报告已更新"] = bool(adoptions)
        materials = data.get("现场材料", [])
        data["已收到材料"] = sum(
            1 for material in materials if material.get("收到") == "已收到"
        )
        data["待采用材料"] = sum(
            1 for material in materials
            if material.get("收到") == "已收到"
            and material.get("采用状态") == "待评估采用"
        )
        data["可继续办理"] = bool(
            order
            and not data.get("历史办结")
            and order.get("提交状态") != "已结束"
        )
        data["待补证事项"] = self._pending_items(data)
        data["办结事实"] = self._closure_facts(data)
        return data

    def _pending_items(self, event: dict[str, Any]) -> list[str]:
        items: list[str] = []
        for segment in event.get("区段明细", []):
            if segment.get("需复核"):
                items.append(
                    f"{segment.get('名称')}（{segment.get('范围')}）尚未复核封控，"
                    f"需要现场复核材料后才能办理"
                )
        for material in event.get("现场材料", []):
            if material.get("收到") != "已收到":
                items.append(
                    f"现场材料 v{material.get('版本')}（{material.get('量测')}）尚未收到"
                )
            elif material.get("采用状态") == "待评估采用":
                items.append(
                    f"现场材料 v{material.get('版本')}（{material.get('量测')}，"
                    f"经手人{material.get('经手人')}）已收到，仍待评估采用"
                )
        for segment in event.get("区段明细", []):
            if segment.get("封控") == "已封控" and segment.get("临时警示") != "已确认":
                items.append(f"{segment.get('名称')}已封控，临时警示尚未确认")
        return items

    def _closure_facts(self, event: dict[str, Any]) -> dict[str, Any]:
        adoptions = event.get("评估采用", [])
        return {
            "状态": event.get("状态"),
            "办结记录": event.get("办结记录"),
            "巡护人员": event.get("巡护人员"),
            "采用材料": [
                {
                    "采用": adoption.get("id"),
                    "评估": adoption.get("评估"),
                    "区段": adoption.get("区段"),
                    "材料": adoption.get("材料"),
                    "版本": adoption.get("版本"),
                    "量测": adoption.get("量测"),
                    "经手人": adoption.get("经手人"),
                    "照片": adoption.get("照片"),
                    "采用时间": adoption.get("采用时间"),
                }
                for adoption in adoptions
            ],
            "现场照片": event.get("现场照片", []),
        }

    def patrol_detail(self, record_id: int) -> dict[str, Any] | None:
        record = store.find("patrol_record", record_id)
        if record is None:
            return None
        event = self.find_event(record.get("事件")) if record.get("事件") else None
        if event is None:
            event = next(
                (row for row in self.events() if int(row.get("巡护记录", 0)) == record_id),
                None,
            )
        if event is None:
            return {
                "record": record,
                "event": None,
                "封控事实": [],
                "待补证事项": [],
                "采用材料": [],
                "巡护人员": record.get("巡护人员"),
            }
        detail = self.detail(event)
        return {
            "record": record,
            "event": detail,
            "封控事实": detail.get("区段明细", []),
            "待补证事项": detail.get("待补证事项", []),
            "采用材料": detail.get("办结事实", {}).get("采用材料", []),
            "巡护人员": detail.get("巡护人员"),
        }

    def assessment_detail(self, assessment_id: int) -> dict[str, Any] | None:
        assessment = store.find("threat_assessment", assessment_id)
        if assessment is None:
            return None
        event = self.find_event(assessment.get("事件")) if assessment.get("事件") else None
        if event is None:
            return {
                "assessment": assessment,
                "event": None,
                "采用记录": [],
                "报告已更新": False,
                "待补证事项": [],
            }
        adoptions = [
            adoption for adoption in event.get("评估采用", [])
            if str(adoption.get("评估")) == str(assessment_id)
        ]
        return {
            "assessment": assessment,
            "event": self.detail(event),
            "采用记录": adoptions,
            # 评估尚未采用处置时，报告不得显示为已更新。
            "报告已更新": bool(adoptions),
            "待补证事项": self.detail(event).get("待补证事项", []),
        }

    # ── 动作 ──
    def run_action(self, payload: dict[str, Any]) -> tuple[dict[str, Any] | None, str]:
        action = str(payload.get("action") or "").strip()
        if not action:
            return None, "缺少动作"
        reference = (
            payload.get("event_id") or payload.get("event")
            or payload.get("event_ref") or payload.get("事件")
        )

        with store.edit(self.MODULE):
            event = self.find_event(reference)
            if event is None:
                return None, f"事件 {reference} 不存在"
            order_ref = payload.get("order_id") or payload.get("order") or payload.get("处置单")
            order = None
            if order_ref:
                owner, found = self.find_order_anywhere(order_ref)
                if found is None:
                    return None, f"处置单 {order_ref} 不存在"
                if owner is None or owner.get("id") != event.get("id"):
                    return None, (
                        f"处置单 {order_ref} 属于事件 {owner.get('事件编号') if owner else '未知'}，"
                        "不能用于当前事件的补证"
                    )
                order = found
            else:
                order = (event.get("处置单") or [None])[0]

            try:
                message = self._dispatch(event, order, action, payload)
            except FollowUpError as error:
                return None, str(error)
            adoption = (event.get("评估采用") or [None])[-1]
            closed = event.get("状态") == "已办结"
            recent_assessment = event.get("最近采用评估") or event.get("办结评估")

        # 评估模块在独立事务中同步，确保采用结果和报告状态真正落库。
        if recent_assessment is not None:
            self._sync_assessment(event, recent_assessment, adoption, closed)
        return self.detail(event), message

    def _sync_assessment(
        self,
        event: dict[str, Any],
        assessment_ref: Any,
        adoption: dict[str, Any] | None,
        closed: bool,
    ) -> None:
        with store.edit("threat_assessment"):
            for assessment in store.rows("threat_assessment"):
                if str(assessment.get("id")) != str(assessment_ref):
                    continue
                if adoption is not None:
                    assessment["最近采用"] = {
                        "采用": adoption.get("id"),
                        "材料": adoption.get("材料"),
                        "版本": adoption.get("版本"),
                        "量测": adoption.get("量测"),
                        "经手人": adoption.get("经手人"),
                        "区段": adoption.get("区段"),
                        "采用时间": adoption.get("采用时间"),
                    }
                if closed:
                    assessment["status"] = "已签发"
                    assessment["pending"] = False
                    assessment["备注说明"] = (
                        f"事件{event.get('事件编号')}全段封控证据已核实并经评估采用，报告已更新"
                    )
                elif assessment.get("status") == "评估中":
                    assessment["备注说明"] = (
                        f"已采用{adoption.get('区段名称')}现场材料v{adoption.get('版本')}"
                        f"（{adoption.get('量测')}，经手人{adoption.get('经手人')}）"
                        if adoption else str(assessment.get("备注说明", ""))
                    )

    def _dispatch(
        self,
        event: dict[str, Any],
        order: dict[str, Any] | None,
        action: str,
        payload: dict[str, Any],
    ) -> str:
        if action in ("提交临时处置凭据", "提交临时凭据", "临时处置"):
            return self._submit_temporary(event, order, payload)
        if action in ("提交评估", "提交评估采用", "评估采用", "采用现场材料"):
            return self._adopt(event, order, payload)
        if action in ("确认临时警示", "办理临时警示"):
            return self._confirm_warning(event, payload)
        if action in ("复核通过", "提交复核材料", "复核外侧段"):
            return self._review(event, order, payload)
        if action in ("办理剩余封控", "剩余封控"):
            return self._seal_remaining(event, order, payload)
        if action in ("确认全段待跟进结束", "结束全段待跟进", "确认办结"):
            return self._close_event(event, payload)
        if action in ("提交更正量测", "更正量测", "提交更正"):
            return self._correct_material(event, payload)
        raise FollowUpError(f"动作「{action}」不属于待跟进处置可执行范围")

    def _guard_history(self, event: dict[str, Any]) -> None:
        if event.get("历史办结") or event.get("状态") == "已办结":
            raise FollowUpError(
                f"事件{event.get('事件编号')}已办结，只能回查；同名第二处以前的办结不能打开成本次补证"
            )

    @staticmethod
    def _set_status(event: dict[str, Any], value: str) -> None:
        event["状态"] = value
        event["status"] = value
        event["pending"] = value != "已办结"
        event["abnormal"] = value == "需跟进"

    def _order_for(self, event: dict[str, Any], order: dict[str, Any] | None) -> dict[str, Any]:
        if order is None:
            raise FollowUpError("缺少原处置单，无法办理")
        if order not in event.get("处置单", []):
            raise FollowUpError(
                f"处置单{order.get('处置单号')}不属于当前事件{event.get('事件编号')}"
            )
        return order

    def _segment_for(self, event: dict[str, Any], payload: dict[str, Any]) -> dict[str, Any]:
        ref = payload.get("segment_id") or payload.get("segment") or payload.get("区段")
        if not ref:
            raise FollowUpError("请选择区段")
        text = str(ref).strip()
        for segment in event.get("区段明细", []):
            if text in (str(segment.get("id")), str(segment.get("名称"))):
                return segment
        raise FollowUpError(f"区段「{ref}」不属于事件{event.get('事件编号')}")

    def _material_for(
        self,
        event: dict[str, Any],
        segment: dict[str, Any],
        payload: dict[str, Any],
        *,
        need: str,
    ) -> dict[str, Any]:
        """取本次明确指定的材料；多份候选时必须指定，避免张冠李戴。"""
        candidates = [
            material for material in event.get("现场材料", [])
            if str(material.get("区段")) == str(segment.get("id"))
            and material.get(need) is True
            and material.get("收到") == "已收到"
        ]
        ref = payload.get("material_id") if payload.get("material_id") is not None else payload.get("material")
        if ref is not None:
            return self._resolve_material(event, segment, ref, need=need)
        if not candidates:
            raise FollowUpError(
                f"区段「{segment.get('名称')}」没有可用于本次办理的"
                f"{'封控' if need == '封控证据' else '复核'}材料"
            )
        if len(candidates) > 1:
            versions = "、".join(
                f"v{m.get('版本')}({m.get('量测')})" for m in candidates
            )
            raise FollowUpError(
                f"区段「{segment.get('名称')}」有多份现场材料（{versions}），"
                "请明确选择本次采用的材料"
            )
        return candidates[0]

    def _resolve_material(
        self,
        event: dict[str, Any],
        segment: dict[str, Any],
        ref: Any,
        *,
        need: str,
    ) -> dict[str, Any]:
        material = next(
            (m for m in event.get("现场材料", []) if str(m.get("id")) == str(ref).strip()),
            None,
        )
        if material is None:
            owner, found = self.find_material_anywhere(ref)
            if found is not None:
                raise FollowUpError(
                    f"现场材料{ref}属于事件{owner.get('事件编号')}，不能作为本次事件的补证"
                )
            raise FollowUpError(f"现场材料{ref}不存在")
        if str(material.get("区段")) != str(segment.get("id")):
            raise FollowUpError(
                f"现场材料{material.get('id')}属于区段{material.get('区段')}，与所选区段不一致"
            )
        if material.get(need) is not True:
            label = "封控" if need == "封控证据" else "复核"
            raise FollowUpError(f"现场材料{material.get('id')}不具备{label}证据")
        if material.get("收到") != "已收到":
            raise FollowUpError(f"现场材料{material.get('id')}尚未收到")
        return material

    def _submit_temporary(
        self, event: dict[str, Any], order: dict[str, Any] | None, payload: dict[str, Any]
    ) -> str:
        self._guard_history(event)
        order = self._order_for(event, order)
        segment = self._segment_for(event, payload)
        if segment.get("封控") in ("未封控", "待复核") or segment.get("需复核"):
            raise FollowUpError(
                f"{segment.get('名称')}尚未复核封控，只能等外侧复核通过后再办理；"
                "可先交已封控入口段的临时处置凭据"
            )
        material = self._material_for(event, segment, payload, need="封控证据")
        segment["临时凭据"] = "已提交"
        segment["临时凭据材料"] = material.get("id")
        order["临时凭据"] = "已提交"
        order["临时凭据材料"] = material.get("id")
        order.setdefault("临时凭据时间", _now())
        if order.get("提交状态") == "未开始":
            order["提交状态"] = "原提交尚未结束"
        if event.get("状态") == "需跟进":
            self._set_status(event, "办理中")
        return (
            f"已按{segment.get('名称')}提交临时处置凭据，"
            f"采用现场材料v{material.get('版本')}（{material.get('量测')}，"
            f"经手人{material.get('经手人')}）"
        )

    def _adopt(
        self, event: dict[str, Any], order: dict[str, Any] | None, payload: dict[str, Any]
    ) -> str:
        self._guard_history(event)
        order = self._order_for(event, order)
        segment = self._segment_for(event, payload)
        assessment_ref = payload.get("assessment_id") or payload.get("assessment") or payload.get("评估")
        if assessment_ref is None:
            raise FollowUpError("请指定本次评估")
        owner_assessment = None
        for assessment in store.rows("threat_assessment"):
            if str(assessment.get("id")) == str(assessment_ref).strip():
                owner_assessment = assessment
                break
        if owner_assessment is None:
            raise FollowUpError(f"评估{assessment_ref}不存在")
        if str(owner_assessment.get("事件")) != str(event.get("事件编号")):
            raise FollowUpError(
                f"评估{assessment_ref}属于事件{owner_assessment.get('事件')}，"
                f"不属于当前事件{event.get('事件编号')}"
            )
        # 服务端核对所选区段确有封控证据。
        material = self._material_for(event, segment, payload, need="封控证据")
        adoption_id = max(
            (int(item.get("id", 0)) for row in self.events() for item in row.get("评估采用", [])),
            default=0,
        ) + 1
        adoption = {
            "id": adoption_id,
            "评估": owner_assessment.get("id"),
            "事件": event.get("事件编号"),
            "处置单": order.get("处置单号"),
            "区段": segment.get("id"),
            "区段名称": segment.get("名称"),
            "材料": material.get("id"),
            "版本": material.get("版本"),
            "量测": material.get("量测"),
            "经手人": material.get("经手人"),
            "照片": material.get("照片", []),
            "采用方式": "评估采用",
            "采用时间": _now(),
        }
        event.setdefault("评估采用", []).append(adoption)
        material["采用状态"] = "已采用"
        material["采用评估"] = owner_assessment.get("id")
        material["采用时间"] = adoption["采用时间"]
        order["评估提交"] = "已提交评估"
        segment["评估提交"] = "已采纳"
        if segment.get("临时凭据") == "已提交":
            order["临时凭据材料"] = segment.get("临时凭据材料")
        event["最近采用评估"] = owner_assessment.get("id")
        return (
            f"评估{owner_assessment.get('id')}已采用{segment.get('名称')}"
            f"现场材料v{material.get('版本')}（{material.get('量测')}，"
            f"经手人{material.get('经手人')}）"
        )

    def _confirm_warning(self, event: dict[str, Any], payload: dict[str, Any]) -> str:
        segment = self._segment_for(event, payload)
        assessment_ref = payload.get("assessment_id") or payload.get("assessment") or payload.get("评估")
        adoptions = [
            adoption for adoption in event.get("评估采用", [])
            if str(adoption.get("区段")) == str(segment.get("id"))
            and (assessment_ref is None or str(adoption.get("评估")) == str(assessment_ref).strip())
        ]
        if not adoptions:
            raise FollowUpError(
                f"{segment.get('名称')}尚无评估采用的封控凭据，不能确认临时警示"
            )
        adoption = adoptions[-1]
        segment["临时警示"] = "已确认"
        order = (event.get("处置单") or [None])[0]
        if order is not None:
            order["临时警示"] = "已确认"
        segment["警示凭据"] = {
            "采用": adoption.get("id"),
            "评估": adoption.get("评估"),
            "材料": adoption.get("材料"),
            "版本": adoption.get("版本"),
            "量测": adoption.get("量测"),
            "经手人": adoption.get("经手人"),
        }
        return (
            f"已按{segment.get('名称')}实际采用的现场材料"
            f"v{adoption.get('版本')}（{adoption.get('量测')}）确认临时警示"
        )

    def _review(
        self, event: dict[str, Any], order: dict[str, Any] | None, payload: dict[str, Any]
    ) -> str:
        self._guard_history(event)
        self._order_for(event, order)
        segment = self._segment_for(event, payload)
        material_ref = payload.get("material_id") if payload.get("material_id") is not None else payload.get("material")
        if material_ref is not None:
            material = self._material_for(event, segment, payload, need="复核证据")
        else:
            material = self._add_material(
                event,
                segment,
                payload,
                source="复核现场",
                sealing=True,
                review=True,
            )
        segment["复核"] = "已核实"
        segment["需复核"] = False
        segment["复核材料"] = material.get("id")
        if event.get("状态") == "需跟进":
            self._set_status(event, "办理中")
        return (
            f"{segment.get('名称')}已复核通过，复核材料v{material.get('版本')}"
            f"（{material.get('量测')}，经手人{material.get('经手人')}）"
        )

    def _seal_remaining(
        self, event: dict[str, Any], order: dict[str, Any] | None, payload: dict[str, Any]
    ) -> str:
        self._guard_history(event)
        order = self._order_for(event, order)
        segment = self._segment_for(event, payload)
        if segment.get("复核") != "已核实":
            raise FollowUpError(
                f"{segment.get('名称')}尚未复核通过，不能办理剩余封控"
            )
        if segment.get("封控") == "已封控":
            raise FollowUpError(f"{segment.get('名称')}已经封控，无需重复办理")
        review_ref = segment.get("复核材料")
        if payload.get("量测") or payload.get("measurement") or payload.get("photos") or payload.get("照片"):
            material = self._add_material(
                event, segment, payload, source="剩余封控", sealing=True, review=False
            )
        elif review_ref is not None:
            material = next(
                (m for m in event.get("现场材料", []) if str(m.get("id")) == str(review_ref)),
                None,
            )
            if material is None:
                raise FollowUpError(f"复核材料{review_ref}不存在")
            material["封控证据"] = True
        else:
            raise FollowUpError("请先提交外侧复核材料，或填写本次封控量测")
        segment["封控"] = "已封控"
        segment["封控材料"] = material.get("id")
        segment["临时凭据"] = "已提交"
        segment["临时凭据材料"] = material.get("id")
        order["剩余封控"] = "已办理"
        return (
            f"已从原处置单{order.get('处置单号')}办理{segment.get('名称')}剩余封控，"
            f"封控材料v{material.get('版本')}（{material.get('量测')}）"
        )

    def _close_event(self, event: dict[str, Any], payload: dict[str, Any]) -> str:
        self._guard_history(event)
        assessment_ref = payload.get("assessment_id") or payload.get("assessment") or payload.get("评估")
        unresolved = []
        for segment in event.get("区段明细", []):
            if segment.get("复核") != "已核实":
                unresolved.append(f"{segment.get('名称')}尚未复核")
                continue
            if segment.get("封控") not in ("已封控", "已临时封控"):
                unresolved.append(f"{segment.get('名称')}尚未封控")
                continue
            adopted = [
                adoption for adoption in event.get("评估采用", [])
                if str(adoption.get("区段")) == str(segment.get("id"))
                and (assessment_ref is None or str(adoption.get("评估")) == str(assessment_ref).strip())
            ]
            if not adopted:
                unresolved.append(f"{segment.get('名称')}尚无评估采用的封控凭据")
        if unresolved:
            raise FollowUpError("尚不能结束全段待跟进：" + "；".join(unresolved))
        self._set_status(event, "已办结")
        event["办结记录"] = {
            "事件": event.get("id"),
            "事件编号": event.get("事件编号"),
            "评估": assessment_ref,
            "办结时间": _now(),
            "说明": "全段封控证据已核实并经评估采用",
        }
        for order in event.get("处置单", []):
            order["状态"] = "已办结"
            order["提交状态"] = "已结束"
            order["结束时间"] = _now()
        event["办结评估"] = assessment_ref
        return f"事件{event.get('事件编号')}全段待跟进已结束"

    def _correct_material(self, event: dict[str, Any], payload: dict[str, Any]) -> str:
        self._guard_history(event)
        base_ref = payload.get("material_id") if payload.get("material_id") is not None else payload.get("material")
        if base_ref is None:
            raise FollowUpError("请选择要更正的现场材料")
        base = next(
            (m for m in event.get("现场材料", []) if str(m.get("id")) == str(base_ref).strip()),
            None,
        )
        if base is None:
            raise FollowUpError(f"现场材料{base_ref}不属于事件{event.get('事件编号')}")
        measurement = str(payload.get("量测") or payload.get("measurement") or "").strip()
        if not measurement:
            raise FollowUpError("请填写更正后的量测")
        handler = str(payload.get("经手人") or payload.get("handler") or "").strip()
        material = self._add_material(
            event,
            self._segment_for(event, {"segment_id": base.get("区段")}),
            {
                "量测": measurement,
                "经手人": handler or base.get("经手人"),
                "照片": payload.get("照片") or payload.get("photos") or base.get("照片", []),
                "说明": (
                    f"更正base#{base.get('id')}：先前量测{base.get('量测')}，"
                    f"经手人{base.get('经手人')}仍保留"
                ),
            },
            source="更正",
            sealing=bool(base.get("封控证据")),
            review=bool(base.get("复核证据")),
            base=base,
        )
        return (
            f"已提交更正量测：新版本v{material.get('版本')}为{material.get('量测')}，"
            f"经手人{material.get('经手人')}；先前{base.get('量测')}及经手人"
            f"{base.get('经手人')}仍保留在原材料v{base.get('版本')}"
        )

    def _add_material(
        self,
        event: dict[str, Any],
        segment: dict[str, Any],
        payload: dict[str, Any],
        *,
        source: str,
        sealing: bool,
        review: bool,
        base: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        material_id = max(
            (int(item.get("id", 0)) for row in self.events() for item in row.get("现场材料", [])),
            default=0,
        ) + 1
        version = max(
            (int(item.get("版本", 0)) for item in event.get("现场材料", [])
             if str(item.get("区段")) == str(segment.get("id"))),
            default=0,
        ) + 1
        if not payload.get("量测") and not payload.get("measurement") and source in ("复核现场", "剩余封控"):
            raise FollowUpError("请填写本次现场复核的量测")
        if not str(payload.get("经手人") or payload.get("handler") or "").strip() and base is None:
            raise FollowUpError("请填写本次现场材料的经手人")
        material = {
            "id": material_id,
            "事件": event.get("事件编号"),
            "区段": segment.get("id"),
            "版本": version,
            "量测": str(payload.get("量测") or payload.get("measurement") or segment.get("范围") or "").strip(),
            "经手人": str(payload.get("经手人") or payload.get("handler") or (base.get("经手人") if base else "")).strip(),
            "照片": payload.get("照片") or payload.get("photos") or [],
            "来源": source,
            "收到": "已收到",
            "收到时间": _now(),
            "采用状态": "待评估采用",
            "更正": source == "更正",
            "前版": base.get("id") if base else None,
            "说明": str(payload.get("说明") or ""),
            "封控证据": sealing,
            "复核证据": review,
        }
        event.setdefault("现场材料", []).append(material)
        return material


follow_up_service = FollowUpService()
