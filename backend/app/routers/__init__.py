"""业务路由汇总：所有模块共用一套资源路由，由领域服务完成分派。"""
from __future__ import annotations

from app.routers import resource, cross_module, follow_up

# 固定路径路由必须先于通用资源路由注册，避免被 /api/{module}/{entry_id} 吞掉。
ROUTERS = [cross_module, follow_up, resource]
