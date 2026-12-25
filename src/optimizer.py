"""Cost-aware threshold optimizer: which risk cut-off for 'Prepaid only' earns the most money?"""
import numpy as np
import pandas as pd


def optimize(scored, rto_cost, margin_pct, drop_rate, success_rate):
    """Expected net gain of forcing prepaid on COD orders whose risk >= threshold.
    gain_i = p*rto_cost*success_rate  -  (1-p)*margin_pct*order_value*drop_rate"""
    cod = scored[scored.payment_mode == "COD"]
    if len(cod) == 0:
        return None, None
    p, val = cod.rto_probability.values, cod.order_value.values
    gain = p * rto_cost * success_rate - (1 - p) * margin_pct * val * drop_rate
    rows = []
    for t in np.round(np.arange(0.05, 0.96, 0.01), 2):
        m = p >= t
        rows.append({"threshold": t, "net_gain": float(gain[m].sum()), "orders_affected": int(m.sum())})
    curve = pd.DataFrame(rows)
    return curve, curve.loc[curve.net_gain.idxmax()]
