"""Datasheet heat-pump model for the Mitsubishi MSZ-LN25VG + MUZ-LN25VGHZ.
COP from a reversed-Carnot cycle with finite heat-exchanger approach temperatures that grow
with heat output, a constant isentropic-type efficiency eta, a fixed auxiliary (fan/control)
power, and EN 14825 cycling degradation below the minimum modulating output.
Calibrated to the service-manual rated-frequency table; eta then re-anchored to COP 5.52 at
3.2 kW, 7 C outdoor dry bulb (6 C wet bulb), 20 C indoor."""
import numpy as np
from scipy.optimize import least_squares
K = 273.15
# Service manual MUZ-LN25VGHZ, PERFORMANCE DATA HEAT operation at rated frequency (Q kW, input W)
WB = np.array([-25,-20,-15,-10,-5,0,5,10,15,20.])
TAB = {15: ([0.80,1.22,1.60,2.02,2.43,2.85,3.26,3.68,4.06,4.48],[157,232,302,377,452,510,551,586,603,615]),
       21: ([0.74,1.12,1.50,1.92,2.30,2.72,3.10,3.52,3.90,4.30],[168,244,319,406,481,534,574,603,621,644]),
       26: ([0.51,0.90,1.31,1.73,2.14,2.53,2.94,3.36,3.74,4.16],[186,261,348,435,510,563,603,632,650,667])}
DB_MINUS_WB = 1.0   # assumption: outdoor dry bulb ~ wet bulb + 1 K (7/6 C rating point)
CAP_T = np.array([-25.0, -15.0, 7.0]); CAP_Q = np.array([2300.0, 3200.0, 6300.0])
Q_MIN = 1000.0; CD = 0.25
def p_el(Q, Tout, Tin, par):
    """Electrical input [W] for heat Q [W] (Q >= Q_MIN, steady modulation)."""
    eta, ac, ae, paux, b0 = par
    q = Q/1000.0
    Tc = Tin + K + b0 + ac*q; Te = Tout + K - ae*q
    return Q*(Tc-Te)/(eta*Tc) + paux
def fit_table():
    Q=[];P=[];To=[];Ti=[]
    for tin,(qs,ps) in TAB.items():
        Q+=list(np.array(qs)*1000); P+=ps; To+=list(WB+DB_MINUS_WB); Ti+=[tin]*10
    Q,P,To,Ti = map(np.array,(Q,P,To,Ti))
    r = lambda p: (p_el(Q,To,Ti,p)-P)/P
    s = least_squares(r,[0.5,5,5,20,5],bounds=([0.1,0,0,0,0],[1,30,30,150,30]))
    return s.x, Q, P, To, Ti, r(s.x)
def anchored(par, cop_anchor=5.52):
    """Scale eta so COP(3.2 kW, 7 C, 20 C indoor) = cop_anchor exactly."""
    eta, ac, ae, paux, b0 = par
    q=3.2; Tc=20+K+b0+ac*q; Te=7+K-ae*q
    need = 3200.0/cop_anchor - paux
    return np.array([3200.0*(Tc-Te)/(Tc*need), ac, ae, paux, b0])
def q_max(Tout):
    return np.interp(Tout, CAP_T, CAP_Q)
def cop(Q, Tout, Tin, par):
    Q = np.asarray(Q, float)
    Pm = p_el_any(Q, Tout, Tin, par)
    return Q/Pm
def p_el_any(Q, Tout, Tin, par):
    Q = np.asarray(Q, float); Pmin = p_el(Q_MIN, Tout, Tin, par)
    # EN 14825 air-to-air cycling: COP = COP(Qmin) * (1 - Cd (1 - CR)), CR = Q/Qmin
    CR = np.clip(Q/Q_MIN, 0, 1)
    return np.where(Q >= Q_MIN, p_el(np.maximum(Q, Q_MIN), Tout, Tin, par), CR*Pmin/(1 - CD*(1-CR)))
def heat_from_p(P, Tout, Tin, par):
    """Invert p_el_any: heat [W] from electrical input [W] (vectorised, closed form)."""
    eta, ac, ae, paux, b0 = par
    P = np.asarray(P, float); Tout = np.broadcast_to(Tout, P.shape).astype(float)
    Pmin = p_el(Q_MIN, Tout, Tin, par)
    # steady branch: A q^2 + B q - Cc = 0 with q in kW
    T0 = Tin + K + b0; D = Tin + b0 - Tout; A = (ac+ae); x = eta*(P-paux)/1000.0
    B = D - x*ac; Cc = x*T0
    q = (-B + np.sqrt(np.maximum(B*B + 4*A*Cc, 0)))/(2*A)
    Qs = q*1000.0
    Qc = Q_MIN*P*(1-CD)/(Pmin - CD*np.minimum(P, Pmin))
    return np.where(P >= Pmin, Qs, np.clip(Qc, 0, None))
def pel_max(Tout, Tin, par):
    return p_el_any(q_max(Tout), Tout, Tin, par)
if __name__ == '__main__':
    import json
    par, Q, P, To, Ti, res = fit_table()
    for a,b,c,d,e in zip(Q,P,To,Ti,res): print(int(a),int(b),c,d,round(float(e),3), end=' | ')
    print()
    print('table fit eta, ac[K/kW], ae[K/kW], paux[W], b0[K] =', par, 'rel rms', np.sqrt(np.mean(res**2)), 'max', np.abs(res).max())
    pa = anchored(par)
    print('anchored', pa, 'check COP rated', 3200/p_el(3200,7,20,pa))
    out = dict(table_fit=par.tolist(), table_rel_rms=float(np.sqrt(np.mean(res**2))), anchored=pa.tolist())
    for tin in (20, 24):
        print('--- indoor', tin)
        for T in (-25,-15,-10,-5,0,2,7,12):
            qm = q_max(T); pm = pel_max(T, tin, pa)
            row = [T, round(float(qm)), round(float(pm)), round(float(qm/pm),2)] + [round(float(cop(qq,T,tin,pa)),2) for qq in (500,1000,1600,2400,3200,4800,qm)]
            print('T %5.1f Qmax %5d Pelmax %5d COPmax %.2f | COP at 0.5/1.0/1.6/2.4/3.2/4.8/Qmax kW:'%tuple(row[:4]), row[4:])
    # SCOP check, EN 14825 average climate, Pdesignh 3.2 kW at -10 C, indoor 20 C
    tj = np.arange(-10,16); hj = np.array([1,25,23,24,27,68,91,89,165,173,240,280,320,357,356,303,330,326,348,335,315,215,169,151,105,74.])
    load = 3200.0*(tj-16)/(-10-16)
    qd = np.minimum(load, q_max(tj)); pe = p_el_any(qd, tj, 20, pa)
    scop_on = float((load*hj).sum()/((pe*hj).sum() + ((load-qd)*hj).sum()))
    print('SCOP_on average climate (model):', round(scop_on,2), '(datasheet SCOP 5.2 incl. standby/off modes)')
    out['scop_on_average']=scop_on
    json.dump(out, open('cop_model.json','w'), indent=1)
