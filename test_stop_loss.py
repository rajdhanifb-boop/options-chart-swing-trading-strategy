"""Checks of the stop loss rule in bt.py. Run:  python test_stop_loss.py"""
import json, os
import numpy as np
import bt

HERE=os.path.dirname(os.path.abspath(__file__))
START=[100,99,98,99,100,101,102]                 # swing low at 98, no swing high yet
WITH_HIGH=[100,101,105,101,100,98,99,100,101]    # swing high at 105, then swing low at 98

def day(closes,highs=None,lows=None,tf=1):
    """One-strike day. Each value is one tf-minute candle; the last value is held to the end of the day."""
    c=np.repeat(np.array(closes,float),tf); c=np.concatenate([c,np.full(bt.NMIN-len(c),c[-1])])
    h=c.copy()
    for minute,v in (highs or {}).items(): h[minute]=v
    l=c.copy()
    for minute,v in (lows or {}).items(): l[minute]=v
    a={'open':c,'high':h,'low':l,'close':c}
    return {'spot':np.full(bt.NMIN,20000.0),'CE':(np.array([20000]),{20000:0},{k:v.reshape(-1,1) for k,v in a.items()})}

def run(o,tf=1,**kw):
    pnl,_,trades,maxlots=bt.run_day(o,'CE',0,tf,hedge_pct=0,sizes=(1,),**kw)
    return round(pnl/bt.LOT,2),trades,maxlots

def test_no_trade_until_swing_high_exists():
    # 97 breaks the swing low but there is no swing high yet: no sale at 97.
    # The high at 102 is confirmed one candle later, so the sale happens then, at 96.
    assert run(day(START+[97,96,90]))==(96-90,1,1)

def test_trade_when_swing_high_exists():
    assert run(day(WITH_HIGH+[97]))==(0,1,1)

def test_no_trade_when_swing_high_is_below_selling_price():
    # Swing high at 105, then price climbs far above it with a swing low at 113.
    # 112 breaks that low, but a stop at 105 is already below the price, so it is no stop: no sale at 112.
    # The new high at 121 is confirmed one candle later, so the sale happens then, at 111.
    o=day([100,101,105,101,100,116,118,119,120,121,112,111,108],lows={7:113})
    assert run(o)==(111-108,1,1)

def test_close_above_stop_exits():
    assert run(day(WITH_HIGH+[97,106,90]))==(97-106,1,1)

def test_spike_or_equal_close_does_not_exit():
    n=len(WITH_HIGH)
    assert run(day(WITH_HIGH+[97,99,90],highs={n+1:130}))==(97-90,1,1)
    assert run(day(WITH_HIGH+[97,105,90]))==(97-90,1,1)

def test_only_the_trade_timeframe_close_counts():
    n=3*len(WITH_HIGH)
    o=day(WITH_HIGH+[97,99,90],tf=3); c=o['CE'][2]['close']
    c[n+3,0]=110; c[n+4,0]=110      # 1-minute closes above 105, but the 3-minute candle closes at 99
    assert run(o,tf=3)==(97-90,1,1)
    c[n+5,0]=106                    # now the 3-minute candle itself closes above 105
    assert run(o,tf=3)==(97-106,1,1)

def test_percent_and_point_stops():
    for kw in ({'sl_pct':0.1},{'sl_pts':9.7}):     # stop at 106.7
        assert run(day(START+[97,106,107,90]),exit_rule='none',**kw)==(97-107,1,1)

def test_variation_without_stop_is_refused():
    for kw in ({'exit_rule':'none'},{'exit_rule':'none','sl_pct':0},{'sl_pts':-5},{'exit_rule':'typo','sl_pct':0.3}):
        try: run(day(START+[97]),**kw)
        except ValueError: continue
        raise AssertionError(f'accepted {kw}')

def test_every_saved_variation_has_a_stop():
    for f in ('cfg_base.json','cfg_sl.json','cfg_var.json'):
        for _,kw,_ in json.load(open(os.path.join(HERE,f))):
            bt.check_stop_rule(kw.get('exit_rule','swing'),kw.get('sl_pts'),kw.get('sl_pct'))

if __name__=='__main__':
    for name,f in list(globals().items()):
        if name.startswith('test_'): f(); print('ok  ',name)
