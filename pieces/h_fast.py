"""Ops-Core FAST MT Super High Cut helmet (Urban Tan). Coordinates as if each texture were 1024 px, numbers from parts.py h_fast. P turns pixels of the 1932 px map into them."""
k=1024/1932; P=lambda *p:[(x*k,y*k) for x,y in p]
C=dict(angle=205,
 untouched=[],
 textures={
  'helmet_ops_core_fast_LOD0_diff':dict(shade=dict(web=dict(g=1.5,top=2.2),fabric=dict(g=1.2,top=2.0)),                # more pile on the velcro, more of the scratches on the shell
   by_panel=[("web",(112,107,95)),("web",(80,76,66)),("hard",(185,170,128)),("hard",(140,130,100)),("keep",(22,22,20)),("keep",(36,35,32))],
   ids=dict(fabric=[0,4],web=[5,6,7,8,9,11,12,14,16],keep=[1,2,3,13],hard=[10,19,25,28,29]),
   draw=[("web",[P((620,745),(800,737),(1026,787),(990,880),(972,970),(902,957),(890,1124),(940,1126),(985,1142),(1018,1180),(1033,1230),(1018,1280),(985,1318),(940,1334),(888,1338),(902,1504),(972,1492),(990,1575),(1026,1670),(800,1724),(620,1715),(630,1508),(710,1508),(702,1230),(708,950),(630,953)),
      P((1435,868),(1565,882),(1645,828),(1678,920),(1703,1060),(1718,1230),(1703,1400),(1678,1540),(1645,1632),(1565,1578),(1435,1595),(1478,1480),(1505,1350),(1516,1230),(1505,1110),(1478,980))],[0])]),
  'helmet_ops_core_fast_arcs_rails_LOD0_diff':dict(base="hard",ids=dict(keep=[26]),draw=[]),
 })
