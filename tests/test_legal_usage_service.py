from src.legal_usage_service import MatterEvent, meter_events


def test_one_matter_is_billed_once_for_each_business_step() -> None:
    events = [
        MatterEvent("firm-7", "matter-9", "matter_intake"),
        MatterEvent("firm-7", "matter-9", "signed_document_delivery"),
        MatterEvent("firm-7", "matter-9", "deadline_follow_up"),
        MatterEvent("firm-7", "matter-10", "matter_intake"),
    ]

    assert meter_events(events) == {
        "firm-7": {
            "matter_intake": 2,
            "signed_document_delivery": 1,
            "deadline_follow_up": 1,
        }
    }
