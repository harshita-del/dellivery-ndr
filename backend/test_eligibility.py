
from app.integrations.tms.eligibility import RecoveryEligibility


# Current shipment state from our TMS test
shipment = {
    "awb": "DLVS77BF3CA4",
    "status": "REATTEMPT_SCHEDULED",
    "payment_mode": "PREPAID_PENDING",
    "opted_out": False,
    "next_attempt": {
        "date": "2026-12-24",
        "slot": "afternoon",
    },
}


def test_action(action):
    allowed, reason = RecoveryEligibility.check(shipment, action)

    print(f"\nAction: {action}")
    print("Allowed:", allowed)
    print("Reason:", reason)


def main():
    print("Testing current shipment eligibility...")

    test_action("reattempt")
    test_action("prepaid")
    test_action("address")

    print("\nTesting opt-out protection...")

    opted_out_shipment = {
        **shipment,
        "opted_out": True,
    }

    allowed, reason = RecoveryEligibility.check(
        opted_out_shipment, "address"
    )

    print("Allowed:", allowed)
    print("Reason:", reason)

    print("\nTesting terminal shipment protection...")

    delivered_shipment = {
        **shipment,
        "status": "DELIVERED",
    }

    allowed, reason = RecoveryEligibility.check(
        delivered_shipment, "address"
    )

    print("Allowed:", allowed)
    print("Reason:", reason)


if __name__ == "__main__":
    main()
