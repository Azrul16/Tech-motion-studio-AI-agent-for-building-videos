import json
from pathlib import Path
from backend.media.asset_catalog import build_catalog,choose_broll,style_profile


def test_only_surviving_style_files_count_and_apple_metadata_is_ignored(tmp_path):
    folder=tmp_path/'16x9_widescreen';folder.mkdir()
    (folder/'d01__sample.png').write_bytes(b'fixture')
    (folder/'._d02__deleted.png').write_bytes(b'apple metadata')
    (tmp_path/'_design_recipes.json').write_text(json.dumps({'directions':{'d01':{'palette':{'canvas_bg':'#FFFFFF'}},'d02':{'palette':{'canvas_bg':'#000000'}}}}))
    result=build_catalog(tmp_path)
    assert result['role_counts']['reference']==1
    assert set(result['surviving_recipes'])=={'d01'}
    assert style_profile(result)['background']=='#FFFFFF'


def test_broll_matches_subject_and_does_not_reuse_clips_or_insert_style_cards(tmp_path):
    directory=tmp_path/'B rolls';directory.mkdir()
    (directory/'hands_typing_computer_keyboard.mp4').write_bytes(b'fixture')
    (directory/'cybersecurity_hacker_coding.mp4').write_bytes(b'fixture')
    (directory/'electricity_power_grid.mp4').write_bytes(b'fixture')
    reference=tmp_path/'motion_examples_mp4';reference.mkdir()
    (reference/'keyboard_reference.mp4').write_bytes(b'fixture')
    catalog=build_catalog(tmp_path)
    shot={'narration':'Language breaks into tokens.','query':'artificial intelligence'}
    used=set()
    chosen=choose_broll(shot,catalog,used)
    assert chosen and 'hands_typing' in chosen['path']
    assert choose_broll(shot,catalog,used) is None


def test_computing_power_does_not_select_electricity_footage(tmp_path):
    folder=tmp_path/'B rolls';folder.mkdir()
    (folder/'high_voltage_electricity_power_grid_towers.mp4').write_bytes(b'fixture')
    shot={'narration':'Computing power drives machine learning.','query':'artificial intelligence'}
    assert choose_broll(shot,build_catalog(tmp_path),set()) is None
