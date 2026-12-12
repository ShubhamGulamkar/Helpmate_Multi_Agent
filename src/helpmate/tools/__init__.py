from helpmate.tools.approval_tools import create_approval_tools
from helpmate.tools.cmdb_tools import create_cmdb_tools
from helpmate.tools.common import ToolContext, ToolSpec
from helpmate.tools.escalation_tools import create_escalation_tools
from helpmate.tools.kb_tools import create_kb_tools
from helpmate.tools.notification_tools import create_notification_tools
from helpmate.tools.search_tools import create_search_tools
from helpmate.tools.ticket_tools import create_ticket_tools

_FACTORIES = (
    create_ticket_tools, create_search_tools, create_kb_tools, create_cmdb_tools,
    create_notification_tools, create_escalation_tools, create_approval_tools,
)


def build_toolset(ctx: ToolContext) -> list[ToolSpec]:
    return [spec for factory in _FACTORIES for spec in factory(ctx)]


__all__ = ["ToolContext", "ToolSpec", "build_toolset"]
