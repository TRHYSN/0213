from longrun.models import FeatureItem, ProviderRequest


def test_feature_item_defaults() -> None:
    f = FeatureItem(id="F1", description="desc")
    assert f.category == "functional"
    assert f.passes is False
    assert isinstance(f.steps, list)


def test_provider_request_requires_prompt() -> None:
    req = ProviderRequest(system_prompt="sys", user_prompt="user")
    assert req.system_prompt == "sys"
    assert req.user_prompt == "user"

