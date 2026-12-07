"""Lines for tools/build/verify_values.py (P3-audio). Paste RISE_CHECKS into CHECKS; EDITION_CHECKS['og'] is added when the
script is called as verify_values.py BUILT_BUNDLE og. Standalone test: verify_p3a.py BUILT_BUNDLE [movie|og]"""
import sys, json, UnityPy
APPENDED_FROM = 109632640 + 121376      # end of the 1.3.1 .resource stream + fix 2's donor clip: P3 data lies beyond
ED = json.load(open('tools/build/editions.json'))
RISE_CHECKS = [
    ('P3a rise music clip', 8682140904801167116, lambda t: t['m_Name'] == '04_Rising_Old' and abs(t['m_Length'] - (143.232 + ED['rising_music']['lead_silence'])) < 0.01
        and t['m_Channels'] == 2 and t['m_Frequency'] == 48000 and t['m_Resource']['m_Offset'] >= APPENDED_FROM and t['m_Resource']['m_Offset'] % 32 == 0),
    ('P3a Sinkhole Music source on', 2953550898714604329, lambda t: t['m_Enabled'] == 1 and t['m_Resource']['m_PathID'] == 8682140904801167116),
    ('P3a Music GO active', -7550899719202977543, lambda t: bool(t['m_IsActive']) and t['m_Name'] == 'Music'),
    ('P3a Rise clip without PlayRise', -8778586274648134509, lambda t: len(t['m_Events']) == 20 and all(e['functionName'] != 'PlayRise' for e in t['m_Events'])),
]
EDITION_CHECKS = {'movie': [], 'og': [(f"P3b og {e['old_name']}", e['clip'], lambda t: t['m_Resource']['m_Offset'] >= APPENDED_FROM and t['m_Frequency'] == 48000)
                                      for e in ED['editions']['og']['clips']]}
EDITION_CHECKS['og'] += [('P3b og rise horn close', 7425352382302704557, lambda t: abs(t['m_Length'] - 13.90) < 0.05 and t['m_Channels'] == 2),
                         ('P3b og rise horn far', 4416591281075964200, lambda t: abs(t['m_Length'] - 13.90) < 0.05 and t['m_Channels'] == 2),
                         ('P3b og rise horn mid', 1840338292820522878, lambda t: t['m_Name'] == '05hornyHorns' and abs(t['m_Length'] - 13.90) < 0.05)]
if __name__ == '__main__':
    env = UnityPy.load(sys.argv[1]); objs = {o.path_id: o for o in env.objects}
    checks = RISE_CHECKS + EDITION_CHECKS[sys.argv[2] if len(sys.argv) > 2 else 'movie']
    bad = 0
    for name, pid, fn in checks:
        try: ok = bool(fn(objs[pid].read_typetree()))
        except Exception as ex: ok = False; name += f' ({type(ex).__name__}: {ex})'
        bad += not ok
        if not ok or name.startswith('P3a'): print('OK  ' if ok else 'FAIL', name)
    print(len(checks), 'checks', 'FAILED' if bad else 'ALL VALUES PRESENT', bad)
