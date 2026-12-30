from rpg_cli.i18n import I18n
from rpg_cli.llm.tools_schema import TOOLS_FOR_GM, TOOLS_FOR_PLAYER, build_tool_schemas, tools_for_role


def test_i18n_defaults_to_requested_language():
    en = I18n("en")
    pt = I18n("pt")
    assert "type /help" in en.t("cli.welcome")
    assert "escreve /help" in pt.t("cli.welcome")


def test_i18n_falls_back_to_english_for_missing_locale():
    i18n = I18n("xx-not-a-real-locale")
    assert i18n.t("cli.welcome") == I18n("en").t("cli.welcome")


def test_i18n_falls_back_to_english_for_missing_key():
    i18n = I18n("pt")
    # dotted key that doesn't exist anywhere -> returns the key itself
    assert i18n.t("nonexistent.key.path") == "nonexistent.key.path"


def test_tool_schemas_are_localized():
    en_schemas = build_tool_schemas(I18n("en"))
    pt_schemas = build_tool_schemas(I18n("pt"))
    assert en_schemas["roll_check"]["function"]["description"] != pt_schemas["roll_check"]["function"]["description"]
    # structure (names, required params) stays identical across languages
    assert set(en_schemas.keys()) == set(pt_schemas.keys())
    assert (
        en_schemas["roll_check"]["function"]["parameters"]["required"]
        == pt_schemas["roll_check"]["function"]["parameters"]["required"]
    )


def test_tools_for_role_subsets():
    gm_tools = tools_for_role(I18n("en"), "llm_gm")
    player_tools = tools_for_role(I18n("en"), "llm_player")
    gm_names = {t["function"]["name"] for t in gm_tools}
    player_names = {t["function"]["name"] for t in player_tools}
    assert gm_names == set(TOOLS_FOR_GM)
    assert player_names == set(TOOLS_FOR_PLAYER)
    assert "init_ruleset" not in player_names
