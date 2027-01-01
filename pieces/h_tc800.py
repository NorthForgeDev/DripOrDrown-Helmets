"""MSA Gallet TC 800 High Cut combat helmet (Black). Coordinates as if each texture were 1024 px, numbers from parts.py h_tc800. The velcro covers nearly the whole shell, so it is printed too."""
C=dict(angle=205,
 untouched=[],
 textures={
  'helmet_msa_nvg_d':dict(
   base='hard',
   ids={},
   draw=[],
  ),
  'helmet_msa_sidemount_d':dict(
   base='hard',
   ids={},
   draw=[],
  ),
  'helmet_tc800_d':dict(
   base='hard',
   shade={'web': {'g': 1.5, 'top': 2.2}, 'fabric': {'g': 1.2, 'top': 2.0}},
   ids={'fabric': [1, 2, 5, 15], 'keep': [0, 3, 4, 6, 7, 8, 9, 10, 11, 12, 14, 18, 26], 'web': [17, 20, 21, 22, 24, 27, 36, 45, 33, 34, 35, 37, 41, 46, 48, 52, 54, 59]},
   draw=[('keep', [(13.5, (579.4, 307.2)), (13.5, (173.5, 523.9)), (13.5, (441.9, 496.9)), (13.5, (850.5, 284.6))], [1, 2])],
  ),
 })
