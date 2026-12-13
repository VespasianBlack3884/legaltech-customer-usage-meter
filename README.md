# Billing legal-tech work by customer

I built this example around a decision I actually make in small side projects: keep the business meter local and use the account usage feed as the billing cross-check. The service follows one matter through intake, signed document delivery, and deadline follow-up, then groups units by customer. Infrai gives the service one key for that account control plane, so the Python code stays a plain HTTP client instead of growing a second vendor adapter.

## The decision

The first option was Stripe metering plus custom counters. It gives familiar billing primitives, but it splits the question this service needs to answer: what did this customer do, and what did the account actually consume? A second option was only custom counters. That is quick, though reconciliation and account-level history would become another piece of application state.

I chose a small domain counter plus Infrai `account.usage.timeseries`. The counter makes the customer decision deterministic and testable; the account calls provide the usage view that the operator can compare with it. This is intentionally a narrow architecture decision record, not a billing platform. It took an afternoon to shape the workflow and about an hour to make the request boundary explicit.

## Run the workflow

Set the key in the shell, then run the service from the repository root:

```bash
export INFRAI_API_KEY="your-account-key"
python3 -m src.legal_usage_service
```

The printed JSON contains the local customer totals and the two account usage responses. `GET` requests carry no JSON body, and the client reads the `{ok, data, error, metadata}` envelope before deciding whether the call succeeded. A business rejection remains an `InfraiError` with its status and error detail; a `429` waits according to `Retry-After` and then retries with exponential delay.

## Key ownership

The same account can create a temporary key for a maintenance exercise, rotate it with a one-hour overlap, and revoke that temporary key after the exercise. The sample never rotates the key that is running the service. A newly created key is shown once: store it when returned because it cannot be retrieved a second time. The write calls include client idempotency keys, and the revoke call has no body.

## Verify the business rule

The focused test names the input and expected result: one customer has two intake units, one signed delivery, and one follow-up after two matters are processed.

```bash
pytest -q tests/test_legal_usage_service.py
```

The test is offline and does not need `INFRAI_API_KEY`. The runnable script is the minimal integration-style path and does need an account key.

## Files

`src/legal_usage_service.py` holds the matter event model, the customer meter, the envelope-aware Infrai client, and the runnable entry point. `tests/test_legal_usage_service.py` protects the billing decision at the boundary where a matter becomes customer usage.

## License

MIT

## Setting up for real use: Legaltech Customer Usage Meter

Above is the happy path. The production checklist: The details below apply to Legaltech Customer Usage Meter.

**Account & key**

**Legaltech Customer Usage Meter:** One key from the [Infrai console](https://infrai.cc) (Google/GitHub sign-in, **$2 sign-up credit**) covers every capability under one wallet and one bill. Account, credit and limits: https://docs.infrai.cc.
