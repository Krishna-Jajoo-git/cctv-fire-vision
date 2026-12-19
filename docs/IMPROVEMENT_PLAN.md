# CCTV Fire Vision: improvement plan

As of 19 December 2026

## Where we stand

The detector is a working prototype, not yet a product a site can rely on. Its best use today is as a second pair of eyes beside certified fire alarms.

| Measure | Result | Tested on |
| --- | --- | --- |
| Precision / recall / F1 | 81.2% / 75.9% / 78.5% | 4,302 public images |
| Events found | 92% | 80 public video clips |
| False alarms | 3.1 per hour (15 of 16 from one mall clip) | 5.12 hours of normal CCTV |
| Recall in simulated rain and darkness | under 50% (from 77%) | 400 images |

Nothing has been measured on our own cameras or at a real industrial site.

## Areas to improve

Reliable alerts and real-site testing come first, because without them no buyer can trust the rest. P1 is needed before any pilot, P2 before selling, P3 later.

| Priority | Area | What to do | Done when |
| --- | --- | --- | --- |
| P1 | Alerts | Siren and relay output, SMS or calls, retry and escalation | A test fire reaches a person even if the first alert fails |
| P1 | Camera health | Auto-reconnect; warn when a camera is offline or blocked, without an open browser | Unplugging a camera raises a warning |
| P1 | False alarms | Collect normal footage from real sites and retrain on the mistakes | A measured rate per camera per day that the site accepts |
| P1 | Missed fires | Add night, rain, dust, fog and small-smoke footage | Recall and seconds to alarm reported for each condition |
| P1 | Security | Login on by default, roles checked by the server, encrypted access | No control works without sign-in |
| P2 | Deployment | One on-site box with UPS that restarts by itself | It recovers from a power cut unaided |
| P2 | Setup | Per-camera settings and a guided install | An installer adds a camera without a developer |
| P2 | Capacity | Measure cameras per graphics card; optimise the model (ONNX or TensorRT) | A tested camera limit for each hardware tier |
| P3 | Temporal model | Train on much more video; keep it only if it beats the 3-of-8 rule | It cuts false alarms without missing more fires |

## Where the biggest challenges will be

The hardest part is earning trust, which needs evidence and certification more than new features.

1. **False alarms at real sites.** Steam, welding, dust, forklift lights and reflections differ at every site. Staff will ignore a system that cries wolf.
2. **Proving it catches fires.** Real fire footage is scarce, and staged smoke tests need permission and safety cover.
3. **Certification.** Video detectors are tested to [ISO 7240-29](https://committee.iso.org/standard/83347.html?browse=ics) or [FM 3232](https://www.fmapprovals.com/-/media/Feature/Approval-Standards/3232-pdf.pdf). Expect significant cost and time; we have no quote yet.
4. **Licensing.** Our detector uses YOLO11. Closed or commercial use [needs an Ultralytics licence](https://www.ultralytics.com/license), or all our code must be open under AGPL-3.0.
5. **Hard conditions.** Darkness, high ceilings, dirty lenses, and fires hidden inside electrical panels.
6. **Trust and liability.** A missed fire can cost lives. Contracts and insurance must say clearly that we supplement certified alarms.
7. **Support.** A small team has to install, maintain and answer alarm-related problems at any hour.
8. **Privacy.** Sites will ask where video is stored and who can see their workers.

## Making it cost effective and worth it

Sell it as an early-warning add-on that reuses the cameras a site already owns. The buyer then avoids most hardware cost.

### Keep costs low

- Use existing IP cameras; add one on-site box, not a cloud GPU for each customer.
- Analyse 2 frames per second, as now, so one box can serve many cameras. The number is still to be measured.
- Offer a small box for a few cameras and a larger one for big sites.
- Process video on site, which saves internet bandwidth and eases privacy concerns.
- Choose a detector licence early, comparing the Ultralytics fee with a permissively licensed model.

### Make it worth paying for

- Cover open yards, loading bays and tall halls, where ceiling detectors are slow or absent.
- Show a picture with every alert, so a guard can check in seconds.
- Give a monthly report of incidents and camera health for safety audits.
- Sell installation and a yearly support plan.

### Fit each industry

| Site | Main need | What to tune |
| --- | --- | --- |
| Warehouses | Early smoke under high ceilings | Camera placement, aisle views |
| Factories | Ignore welding, sparks and steam | Zones and site-specific retraining |
| Cold storage | Low light and condensation | Night and fog footage |
| Electrical rooms | Very early warning | Pair with point or aspirating detectors |
| Yards and parking | No ceiling detectors possible | Weather and distance testing |

**Pricing to test (our assumption, not market research):** a paid pilot under ₹50,000 for 4 cameras, then a yearly fee per camera. Check it with a few site owners before fixing it.

## Roadmap

Move to the next step only when the one before it has passed.

1. **Fix the basics.** Finish the P1 alert, camera health and security work.
2. **Settle the licence.** Decide between paying Ultralytics and changing the model.
3. **Pilot at one friendly site.** Run beside certified alarms and log every alert.
4. **Retrain and report.** Publish false alarms per camera per day and seconds to alarm.
5. **Package the product.** On-site box, UPS, guided setup, support plan.
6. **Start certification.** Ask a test lab for scope, cost and time early, then submit.
7. **Sell more widely.** Add industries one at a time, each with its own test footage.

## Open questions

- [ ] Which site can we pilot at?
- [ ] Which industry do we target first?
- [ ] What budget can we spend on licence and certification?
