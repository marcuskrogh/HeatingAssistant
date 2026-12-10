"""Figures in the plot_model_fit.py design (palette, 12x6, 'Figure N — title', grid, constraint limits as shading only)."""
import sys, json, pickle, numpy as np, pandas as pd
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt, matplotlib.dates as mdates
sys.path.insert(0,'/workspace/heating/rooms/refit-2026-12-05'); sys.path.insert(0,'/workspace/heating/ha-datasheet-hp/research/lr-datasheet-refit-2026-12-05')
import cop_model as M
from st_load import *
C_MEASURED="#2196F3";C_PREDICTED="#FF9800";C_SETPOINT="#4CAF50";C_CONSTRAINT="#F44336";C_RESIDUAL="#9C27B0";C_HEATING="#4CAF50";C_SOLAR="#FF9800";C_EXT_LOSS="#F44336";C_INTER_ROOM="#2196F3";C_GRID="#E0E0E0"
TZ='Europe/Copenhagen'
FIGSIZE=(12,6);DPI=100
def style(ax,title,xl,yl):
    ax.set_facecolor('white');ax.grid(color=C_GRID,linewidth=0.8);ax.set_title(title,fontsize=10,pad=4);ax.set_xlabel(xl,fontsize=8);ax.set_ylabel(yl,fontsize=8);ax.tick_params(labelsize=7)
    for s in ax.spines.values(): s.set_color(C_GRID)
def tfmt(ax):
    ax.xaxis.set_major_formatter(mdates.DateFormatter('%H:%M',tz=TZ)); ax.xaxis.set_major_locator(mdates.HourLocator(interval=1,tz=TZ))
D=pickle.load(open('step_eval.pkl','rb')); idx=D['idx']; meas=D['meas']
res=json.load(open('step_eval.json')); mp={}
blocks=[('0 K','2026-12-06 22:09:41'),('+1 K','2026-12-07 00:09:58'),('+2 K','2026-12-07 02:10:16')]
gap=(pd.Timestamp('2026-12-07 02:56:31',tz=TZ),pd.Timestamp('2026-12-07 03:11:30',tz=TZ))
def marks(ax):
    for lab,t in blocks: ax.axvline(pd.Timestamp(t,tz=TZ),color='grey',lw=0.6,ls=':',alpha=0.8)
    ax.axvspan(*gap,color='grey',alpha=0.15)
# unit sensor and setpoint
cl=load('climate.living_room_heatpump_heatpumpmv'); ct=[(t,a.get('temperature'),a.get('current_temperature')) for t,s,a in cl if a.get('temperature') is not None]
cx=[c[0] for c in ct]; sp=[c[1] for c in ct]; cur=[c[2] for c in ct]
# Fig 1
fig,axes=plt.subplots(1,2,figsize=FIGSIZE,dpi=DPI)
ax=axes[0]
ax.plot(idx,meas,color=C_MEASURED,lw=1.4,label='Living room mean (2 sensors)')
ax.step(cx,cur,where='post',color=C_PREDICTED,lw=1.0,label='Unit room sensor')
ax.step(cx,sp,where='post',color=C_SETPOINT,lw=1.0,ls='--',label='Pump setpoint')
ax.axhspan(26.5,29.5,color=C_CONSTRAINT,alpha=0.12,label='Above abort limit'); ax.axhspan(18,20,color=C_CONSTRAINT,alpha=0.12)
marks(ax); ax.set_ylim(22.5,28); ax.set_xlim(pd.Timestamp('2026-12-06 21:45',tz=TZ),pd.Timestamp('2026-12-07 04:30',tz=TZ)); tfmt(ax)
style(ax,'Living Room: measured, 0 K / +1 K / +2 K blocks','Time (Copenhagen)','Temperature [°C]'); ax.legend(fontsize=7,loc='upper right')
ax=axes[1]; ax.plot(idx,meas,color=C_MEASURED,lw=1.6,label='Measured')
for k,c,ls in (('installed_2026.12.5',C_PREDICTED,'-'),('literal_datasheet',C_RESIDUAL,'-'),('map_comb',C_HEATING,'-')):
    ax.plot(idx,D['preds'][k],color=c,lw=1.2,ls=ls,alpha=0.9,label={'installed_2026.12.5':'Installed set (2026.12.5)','literal_datasheet':'Datasheet, command = power share','map_comb':'Datasheet + measured offset map'}[k])
ax.axhline(meas[0],color='grey',lw=0.8,ls='--',label='Persistence'); marks(ax); tfmt(ax); ax.set_ylim(22.5,27.3)
style(ax,'Free run from 22:10 with the applied offsets (C 20 MJ/K sets)','Time (Copenhagen)','Temperature [°C]'); ax.legend(fontsize=7,loc='upper right')
fig.suptitle('Figure 1 — Temperature History',fontsize=11,y=1.01); fig.tight_layout(); fig.savefig('fig1_temperature_history.png',bbox_inches='tight',dpi=DPI); plt.close(fig)
# Fig 3 power: counter intervals
E=series('sensor.heat_pump_energi').dropna(); E=E[E.index>pd.Timestamp('2026-12-06 21:30',tz=TZ)]
t=E.index; e=E.values; pw=np.diff(e)/(np.diff(t.values).astype('timedelta64[s]').astype(float)/3600)*1000
fig,axes=plt.subplots(1,2,figsize=FIGSIZE,dpi=DPI)
ax=axes[0]
ax.fill_between(t[:-1],0,pw,color=C_HEATING,alpha=0.70,step='post'); ax.step(t[:-1],pw,color=C_HEATING,lw=1.0,where='post')
ax.plot(idx,D['Pel']['map_comb'],color=C_PREDICTED,lw=1.2,label='Measured offset map (model)'); ax.plot(idx,D['Pel']['literal_datasheet'],color=C_RESIDUAL,lw=1.0,label='Command = power share (model)')
marks(ax); tfmt(ax); ax.set_ylim(0,1000); ax.set_xlim(pd.Timestamp('2026-12-06 21:45',tz=TZ),pd.Timestamp('2026-12-07 04:30',tz=TZ))
style(ax,'Electrical power: counter mean per update (green)','Time (Copenhagen)','Power [W]'); ax.legend(fontsize=7,loc='upper left')
ax=axes[1]
ax.fill_between(idx,0,D['Q']['map_comb'],color=C_HEATING,alpha=0.70,step='post'); ax.step(idx,D['Q']['map_comb'],color=C_HEATING,lw=1.0,where='post')
ax.plot(idx,D['Q']['installed_2026.12.5'],color=C_PREDICTED,lw=1.2,label='Installed map (2026.12.5)')
marks(ax); tfmt(ax); ax.set_ylim(0,3500)
style(ax,'Heat to the room: datasheet COP at the mapped power (green)','Time (Copenhagen)','Power [W]'); ax.legend(fontsize=7,loc='upper left')
fig.suptitle('Figure 3 — Heating Power',fontsize=11,y=1.01); fig.tight_layout(); fig.savefig('fig3_heating_power.png',bbox_inches='tight',dpi=DPI); plt.close(fig)
# Fig 5 heat flow breakdown with the step-test fast fit (C 3.2 MJ/K, UA 134 W/K, 600 W), smoothed 3 steps
UA,CC,QI,G=125.4,2.923e6,600.0,150.27
Tm=pd.Series(meas).interpolate().values; To=D['Tout']; TE=D['Terik']
sm=lambda x,w=3: pd.Series(x).rolling(w,center=True,min_periods=1).mean().values
heat=sm(D['Q']['map_comb']); ext=sm(UA*(To-Tm)); inter=sm(G*(TE-Tm)); gain=np.full(len(Tm),QI)
store=sm(CC*np.gradient(Tm,300.0))
fig,axes=plt.subplots(1,2,figsize=FIGSIZE,dpi=DPI)
ax=axes[0]
ax.fill_between(idx,0,heat,color=C_HEATING,alpha=0.65,label='Heating (measured offset map)'); ax.fill_between(idx,0,gain,color=C_SOLAR,alpha=0.55,label='Internal gain (held 600 W)')
ax.fill_between(idx,0,ext,color=C_EXT_LOSS,alpha=0.45,label='Ext. exchange'); ax.fill_between(idx,0,inter,color=C_INTER_ROOM,alpha=0.45,label="Inter-room (Erik's Room)")
ax.axhline(0,color='grey',lw=0.7,ls='--'); marks(ax); tfmt(ax)
style(ax,'Living Room','Time (Copenhagen)','Power [W]'); ax.legend(fontsize=6,loc='upper right')
ax=axes[1]; net=heat+gain+ext+inter
ax.plot(idx,net,color=C_PREDICTED,lw=1.3,label='Sum of flows'); ax.plot(idx,store,color=C_MEASURED,lw=1.3,label='C dT/dt (C 3.2 MJ/K fast mode)')
ax.axhline(0,color='grey',lw=0.7,ls='--'); marks(ax); tfmt(ax)
style(ax,'Balance check with the step-test fit','Time (Copenhagen)','Power [W]'); ax.legend(fontsize=7,loc='upper right')
fig.suptitle('Figure 5 — Heat Flow Breakdown  (smoothed 3-step MA)',fontsize=11,y=1.01); fig.tight_layout(); fig.savefig('fig5_heat_flow_breakdown.png',bbox_inches='tight',dpi=DPI); plt.close(fig)
# Fig 7 maps
import sys as _s; _s.path.insert(0,'/workspace/heating/ha-datasheet-hp')
from heatingassistant.engine.heat_sources.datasheet_hp import DatasheetHeatPumpModel
dsm=DatasheetHeatPumpModel([[-25,2300],[-15,3200],[7,6300]],cop_rated=5.52,cop_rated_heat=3200,indoor_temp=24)
m2=json.load(open('map_fit2.json')); P7=m2['P7']; k=m2['k']
offs=np.linspace(0,3,31)
def PW(a,b,T): return np.minimum((a+b*offs)*(1+k*(7-T))*P7,dsm.p_el_max(T))
def QH(P,T): return np.array([dsm.heat_from_p(p,T) for p in P])
st=[m2['step']['a'],m2['step']['b']]; nv=[m2['nov']['a'],m2['nov']['b']]; cb=[m2['comb']['a'],m2['comb']['b']]
from heatingassistant.engine.heat_sources.heat_pump import HeatPump
hp=HeatPump('lr','LR',max_power=2340.4,cop_rated=5.859,cop_temp_ref=7.0,min_load_fraction=0.7201,elec_temp_coeff=0.08079,hvac_mode='heat_cool',cooling_cop=2.9)
u=1/(1+np.exp(-5*(offs/1.5-1)))
fig,axes=plt.subplots(1,2,figsize=FIGSIZE,dpi=DPI)
ax=axes[0]; T=5.0
lo=np.minimum(PW(*st,T),PW(*nv,T)); hi=np.maximum(PW(*st,T),PW(*nv,T))
ax.fill_between(offs,lo,hi,color=C_MEASURED,alpha=0.15,label='Range between the two data sources')
ax.plot(offs,PW(*st,T),color=C_PREDICTED,lw=1.2,label='Step test (counter fit)'); ax.plot(offs,PW(*nv,T),color=C_MEASURED,lw=1.2,label='8 Nov-4 Dec meter (hourly, T_out-adjusted)')
ax.plot(offs,PW(*cb,T),color=C_HEATING,lw=2.0,label='Adopted (joint)')
ax.plot(offs,offs/3*dsm.p_el_max(T),color=C_RESIDUAL,lw=1.0,ls='--',label='Old literal map: command = power share')
ax.axhspan(dsm.p_el_max(T),1800,color=C_CONSTRAINT,alpha=0.12); ax.set_xlim(0,3); ax.set_ylim(0,1800)
style(ax,'Offset to electrical power at 5 °C (red: above the unit\'s rated maximum)','Setpoint offset above the unit sensor [K]','Electrical power [W]'); ax.legend(fontsize=7,loc='upper left')
ax=axes[1]
ax.fill_between(offs,QH(lo,T),QH(hi,T),color=C_MEASURED,alpha=0.15)
ax.plot(offs,QH(PW(*st,T),T),color=C_PREDICTED,lw=1.2); ax.plot(offs,QH(PW(*nv,T),T),color=C_MEASURED,lw=1.2)
ax.plot(offs,QH(PW(*cb,T),T),color=C_HEATING,lw=2.0,label='Adopted at 5 °C')
for Tx,ls in ((0.0,'--'),(-10.0,':')): ax.plot(offs,QH(PW(*cb,Tx),Tx),color=C_HEATING,lw=1.2,ls=ls,label='Adopted at %d °C'%Tx)
ax.plot(offs,QH(offs/3*dsm.p_el_max(T),T),color=C_RESIDUAL,lw=1.0,ls='--',label='Old literal map at 5 °C')
ax.plot(offs,[hp.thermal_power(x,5.0) for x in u],color='#795548',lw=1.0,ls='-.',label='Installed map (2026.12.5) at 5 °C')
ax.axhspan(dsm.q_max(T),6500,color=C_CONSTRAINT,alpha=0.12); ax.set_xlim(0,3); ax.set_ylim(0,6500)
style(ax,'Offset to heat (datasheet COP at the power; red: above the rated maximum at 5 °C)','Setpoint offset above the unit sensor [K]','Heat [W]'); ax.legend(fontsize=7,loc='upper left')
fig.suptitle('Figure 7 — Setpoint Offset to Power and Heat',fontsize=11,y=1.01); fig.tight_layout(); fig.savefig('fig7_offset_power_heat_map.png',bbox_inches='tight',dpi=DPI); plt.close(fig)
tab={}
for o in (0,1,2,3):
    r={}
    for Tx in (-10.0,0.0,5.0,7.0):
        r[str(Tx)]=dict(P=float(PW(*cb,Tx)[o*10]),Q=float(QH(PW(*cb,Tx),Tx)[o*10]))
    r['T5_step']=dict(P=float(PW(*st,5.0)[o*10]),Q=float(QH(PW(*st,5.0),5.0)[o*10])); r['T5_nov']=dict(P=float(PW(*nv,5.0)[o*10]),Q=float(QH(PW(*nv,5.0),5.0)[o*10]))
    r['T5_literal']=dict(P=float(o/3*dsm.p_el_max(5.0)),Q=float(QH(np.array([o/3*dsm.p_el_max(5.0)]),5.0)[0])); r['T5_installed']=dict(u=float(u[o*10]),Q=float(hp.thermal_power(u[o*10],5.0)))
    tab[o]=r
json.dump(tab,open('map_table.json','w'),indent=1); print(json.dumps(tab,indent=1))
