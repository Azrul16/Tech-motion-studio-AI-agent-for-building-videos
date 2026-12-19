"""Review real full-band voice and a new script-conditioned ACE-Step soundtrack."""
import argparse
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace
import sys
import uuid
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from backend.audio.processing import process_audio_pipeline,get_audio_info,measure_loudness,run_silero_vad
from backend.audio.ace_step import prepare_music,score_brief,SOURCE_COMMIT
from backend.audio.sound_design import create_sound_mix
from backend.renderer_client.native import NativeRenderer
from backend.renderer_client.editorial import plan_shots
from backend.transcription.whisper import WhisperTranscriber,vocabulary_hint,load_transcription,save_transcription
from backend.alignment.aligner import align_script_to_asr
from backend.alignment.caption_words import align_caption_words


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--voice-only',action='store_true')
    parser.add_argument('--reuse-score',action='store_true');args=parser.parse_args()
    project=ROOT/'output/studio-audio-preview';project.mkdir(exist_ok=True)
    (project/'media').mkdir(exist_ok=True)
    original=ROOT/'test-data/test2.aac';script=(ROOT/'test-data/test2.txt').read_text(encoding='utf-8')
    digest=hashlib.sha256(original.read_bytes()+script.encode()+b'studio48-warm-v2').hexdigest()
    state=project/'voice-source.json'
    reuse=state.is_file() and json.loads(state.read_text()).get('digest')==digest and (project/'audio/mix.wav').is_file()
    if not reuse:
        print('Enhancing the real voice with the 48 kHz studio profile',flush=True)
        process_audio_pipeline(original,project,clean=True,noise_cancellation=True,target_lufs=-16)
        state.write_text(json.dumps({'digest':digest}),encoding='utf-8')
    voice=project/'audio/mix.wav';asr=project/'audio/asr.wav'
    transcript_file=project/'transcription.json'
    if not reuse or not transcript_file.is_file():
        transcript=WhisperTranscriber('base').transcribe(asr,language='en',initial_prompt=vocabulary_hint(script))
        save_transcription(transcript,transcript_file)
    else:transcript=load_transcription(transcript_file)
    _,match=align_caption_words(script,transcript)
    report={'voice':str(voice),'duration':get_audio_info(voice).duration,
        'voice_loudness':measure_loudness(voice),'script_match_coverage':match.get('script_match_coverage')}
    if not args.voice_only:
        aligned=align_script_to_asr(script,transcript,30)
        scenes=[{'text':c.script_text,'start_frame':c.start_frame,'end_frame':c.end_frame} for c in aligned.aligned_clauses]
        scenes[0]['start_frame']=0;scenes[-1]['end_frame']=round(report['duration']*30)
        shots=plan_shots(scenes,30,script)
        context=SimpleNamespace(project_dir=project,script=script,job_id=str(uuid.uuid4()),
            settings={'music_provider':'ace_step','enable_music':True})
        if args.reuse_score:
            music=project/'audio/ace-music.wav'
            metadata=json.loads(music.with_suffix('.json').read_text())
            if metadata.get('source_commit')!=SOURCE_COMMIT or metadata.get('brief',{}).get('topic')!=score_brief(script)['topic']:
                raise RuntimeError('Existing preview score belongs to another script or runtime')
            if get_audio_info(music).duration<report['duration']-.1:raise RuntimeError('Existing score is shorter than the recording')
        else:
            music=prepare_music(NativeRenderer(),context,report['duration'],lambda message,*_:print(message,flush=True))
        final=create_sound_mix(project,voice,report['duration'],shots,generated_music=music,voice_regions=run_silero_vad(asr))
        report.update(music=str(music),mix=str(final),mix_loudness=measure_loudness(final))
    (project/'review.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps(report,indent=2),flush=True)


if __name__=='__main__':main()
