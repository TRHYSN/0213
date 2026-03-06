from longrun.models import ProviderRequest
from longrun.providers.base import create_provider


def test_mock_provider_output_schema() -> None:
    provider = create_provider("mock")
    req = ProviderRequest(
        system_prompt="sys",
        user_prompt="user",
        context_bundle={"selected_feature_id": "F001", "selected_feature_description": "desc"},
    )
    resp = provider.generate(req)
    assert resp.selected_feature_id == "F001"
    assert isinstance(resp.planned_actions, list)
    assert isinstance(resp.patch_text, str)
    assert isinstance(resp.test_commands, list)

