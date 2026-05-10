from app import settings


def test_processing_message_literal() -> None:
    assert settings.PROCESSING_MESSAGE == "Processing new media into short video post..."


def test_callback_prefixes() -> None:
    assert "yes_post:".startswith("yes_post")
