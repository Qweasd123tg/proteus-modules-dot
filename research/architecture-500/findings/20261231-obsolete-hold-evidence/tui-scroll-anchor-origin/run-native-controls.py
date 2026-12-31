from pathlib import Path
import hashlib,json,os,re,shutil,subprocess,sys,time
p=Path(os.environ["ANCHOR_WORK_DIR"]).resolve();root=Path(os.environ["TUI_SOURCE_DIR"]).resolve()
binary=Path(sys.argv[1]).resolve();expected=sys.argv[2]
def sha(f):
 h=hashlib.sha256()
 with f.open('rb') as r:
  for b in iter(lambda:r.read(1024*1024),b''):h.update(b)
 return h.hexdigest()
assert sha(binary)==expected
core=[
 'navigate::a_tab_reopens_where_the_reader_left_it',
 'navigate::line_half_page_and_page_scroll_by_their_distances',
 'navigate::page_up_backfills_then_last_returns_to_the_tail',
 'navigate::first_mounts_the_head_and_newer_rows_mount_on_the_way_down',
 'navigate::message_navigation_aligns_messages_with_the_top',
 'navigate::a_selection_keeps_its_rows_while_the_wheel_moves_away_and_back',
 'navigate::resize_in_the_middle_keeps_the_top_row_across_width_and_height_changes',
 'navigate::resize_right_after_page_up_keeps_the_scrolled_position',
 'navigate::a_streaming_reply_keeps_the_readers_rows_and_is_followed_at_the_bottom',
 'transcript::a_plugins_move_shows_the_way_back_to_the_latest',
 'session_view::a_session_view_lets_go_of_its_settings_listeners',
 'tabs::a_tab_closed_in_another_window_forgets_its_local_view_state',
]
extended=[
 'navigate::paging_away_and_back_returns_to_the_same_rows',
 'navigate::the_history_window_pages_home_to_end_and_back_bounded',
 'navigate::a_resize_in_the_frame_of_a_key_never_skips_rows',
 'middle_scroll::a_held_button_cannot_move_a_different_session',
 'transcript::a_resize_keeps_the_readers_row_at_the_top',
]
# Each exact filter separate process, private fixture state. If a case fails, coordinator may pass old exact artifact
# separately with `--only=<failed selector>` to differentiate baseline failures; no test muting or retry to force pass.
args=sys.argv[3:];selectors=[arg.split('=',1)[1] for arg in args if arg.startswith('--only=')]
if not selectors:selectors=core+(extended if '--extended' in args else [])
label='candidate' if '--baseline' not in args else 'baseline';out=p/f'actual-native-{label}';out.mkdir(exist_ok=False)
rows=[]
for selector in selectors:
 assert re.fullmatch(r'[a-z_]+::[a-z_]+',selector),selector
 assert sha(binary)==expected
 d=out/selector.replace('::','--');d.mkdir()
 env=os.environ.copy();env.pop('OPENCODE_PERF_SITES',None)
 for var,name in [('HOME','home'),('TMPDIR','tmp'),('XDG_CONFIG_HOME','config'),('XDG_CACHE_HOME','cache'),('XDG_STATE_HOME','state'),('XDG_DATA_HOME','data')]:
  q=d/name;q.mkdir();env[var]=str(q)
 if shutil.disk_usage(out).free<64*1024*1024:raise SystemExit('low temp space before native control')
 start=time.monotonic();cmd=['taskset','-c','8',str(binary),'--exact',selector,'--nocapture','--test-threads=1']
 with (d/'run.log').open('wb') as log:
  try:proc=subprocess.run(cmd,cwd=root,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=480);exit=proc.returncode
  except subprocess.TimeoutExpired:exit='timeout'
 text=(d/'run.log').read_text(errors='replace');m=re.search(r'test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored;',text)
 row={'selector':selector,'artifact_sha':expected,'exit':exit,'elapsed_s':time.monotonic()-start,'raw_sha256':sha(d/'run.log'),'counts':list(m.groups()) if m else None,'passed':bool(exit==0 and m and m.group(1)=='ok' and m.group(2)=='1' and m.group(3)=='0')}
 rows.append(row);(d/'result.json').write_text(json.dumps(row,indent=2)+'\n');(out/'results.json').write_text(json.dumps(rows,indent=2)+'\n');print('NATIVE_CONTROL',json.dumps(row,separators=(',',':')),flush=True)
 if not row['passed']: print('FAIL_TAIL','\n'.join(text.splitlines()[-20:]),flush=True)
 if exit=='timeout':break
print('NATIVE_CONTROL_DONE',len(rows),sum(x['passed'] for x in rows),flush=True)
assert len(rows)==len(selectors) and all(x['passed'] for x in rows)
