
import json


from helpmate.tools.common import ToolSpec, ToolContext, to_json, tokenize


def create_cmdb_tools(ctx: ToolContext) -> list[ToolSpec]:

    def get_asset_details(
        affected_system: str
    ) -> str:
        """
        Retrieve asset and application information.
        """

        if not affected_system.strip():
            return to_json({
                "error": "affected_system is required"
            })

        cmdb_file = ctx.data_dir / "cmdb_assets.json"

        if not cmdb_file.exists():
            return to_json({
                "found": False,
                "data_source": "mock_cmdb",
                "message": (
                    "CMDB data file not available. "
                    "No verified asset information can be provided."
                )
            })

        try:
            with cmdb_file.open("r", encoding="utf-8") as file:
                assets = json.load(file)

        except Exception as exc:
            return to_json({
                "error": f"Unable to read CMDB: {exc}"
            })

        matched = []

        for asset in assets:

            names = [asset.get(k, "") for k in ("asset_id", "asset_name", "asset_type")]
            wanted = tokenize(affected_system)
            # "CRM" must match "CRM Application"; every requested word has to appear.
            if wanted and any(wanted <= tokenize(name) for name in names):
                matched.append({**asset, "source_type": "cmdb_asset"})

        return to_json({
            "found": bool(matched),
            "affected_system": affected_system,
            "data_source": "mock_cmdb",
            "assets": matched
        })

    return [
        ToolSpec(
            func=get_asset_details,
            name="get_asset_details",
            description=(
                "Look up an application or IT asset in the CMDB. "
                "Use this when the ticket concerns an application, "
                "infrastructure component, or business-critical system."
            )
        )
    ]
