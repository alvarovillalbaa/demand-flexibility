# Reserve-constrained heat recovery from hourly stock

The [local-cap study](../thermal-recovery-local-cap-v1/README.md)
maximizes stored heat to guard against feeder restrictions. This
successor computes the least stock required for future heat service
and lets a controller pick any heat request inside that reserve band.
It tests a minimal-stock command and one guided by a nominal lower
convex electricity cost. Both use a known planning budget of restricted
hours and measure their effect only through the stock at the next hour.

Let (L_i(k)) be the required opening stock with at most (k)
restricted hours left, and (U_i) the upper stock consistent with
the terminal band. The command targets at least (L_{i+1}(k))
and at most (U_{i+1}) under the nominal cap. A binding restriction
clips the action and yields at least (L_{i+1}(k-1)) by the
backward reserve calculation. When it binds, observed stock is
strictly below the promised stock, allowing the controller to
decrement (k). An unobserved, nonbinding restriction leaves the
stock in (L_{i+1}(k), U_{i+1}), so continuing with the larger
budget is safe. Heat service, the original recovery deadline and
the validated late continuation use the inherited plant tolerances.

The full-preview comparison fits the convex lower envelope of actual
hourly electrical cost, including auxiliaries, with each tape's
caps. Its difference from an executed policy is a bound on the
maximum potential savings, including the relaxation gap.

```sh
python3.12 -B successors/thermal-recovery-reserve-energy-v1/run_reserve.py replay --freeze-sha256 FREEZE_PIN --study-sha256 STUDY_PIN
python3.12 -B successors/thermal-recovery-reserve-energy-v1/run_reserve.py audit --freeze-sha256 FREEZE_PIN --study-sha256 STUDY_PIN
```
