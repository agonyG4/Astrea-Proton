# T4 review — timing lifetimes and range qualification

Typhon 744820b2: stable-low eligibility now requires an integer repeat
factor fitting the whole observed interval window inside the nominal
range. A narrow range cannot be treated as LFC-capable merely because
content is stable. The check does not control the driver or prove LFC.
16 isolated guard tests passed, including an impossible 100 FPS / 120–144
Hz case. The full recorder suite is scheduled in the existing build.

DXVK: start cancellation before device idle, so a presentation worker
cannot starve the submission queue while teardown waits for idle.
After draining, acquire timing then frame mutex, matching feedback
lock order, retire the report-queue cursors at the completed frame ID,
and preserve historical application statistics. Serialize creation with
timing queries, and lock the frame ring in the no-timing query path.
No present-fence or GPU completion bypass. No new per-frame sleeps.
Checked exact patch stack on integrated branch and latest P1 DXVK series;
structural lock-order checks passed. Full compile/runtime pending.
The alternate experimental VKD3D low-latency profile is not the standard
GE-bounded-wait profile; do not assume equivalent teardown behavior.
