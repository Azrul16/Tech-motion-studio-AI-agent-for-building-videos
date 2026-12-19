"""One request, one isolated GPU worker; releases all model memory on exit."""
import json
import os
from pathlib import Path
import math
import hashlib
from contextlib import contextmanager
import sys

ROOT = Path(__file__).resolve().parents[1]
QUANT_DIR=ROOT/'models/ace-step/optimized'
QUANT_FILE=QUANT_DIR/'dit-int8.pt'
QUANT_META=QUANT_DIR/'dit-int8.json'
os.environ.update(HF_HOME=str(ROOT/'.cache/huggingface'),
    TORCH_HOME=str(ROOT/'.cache/torch'), TMP=str(ROOT/'temp'), TEMP=str(ROOT/'temp'),
    ACESTEP_CHECKPOINTS_DIR=str(ROOT/'models/ace-step'), HF_HUB_OFFLINE='1',
    TRANSFORMERS_OFFLINE='1', TOKENIZERS_PARALLELISM='false')
sys.path.insert(0, str(ROOT/'.tools/ace-step'))


def main():
    import torch
    import soundfile as sf
    from acestep.handler import AceStepHandler
    from acestep.inference import GenerationParams, GenerationConfig, generate_music
    import torchao  # Fail before loading weights if the quantizer is incompatible.
    from torchao.dtypes import AffineQuantizedTensor
    compatible=torch._has_compatible_shallow_copy_type
    def quantized_copy_compatible(old,new):
        if isinstance(old,AffineQuantizedTensor) or isinstance(new,AffineQuantizedTensor):
            return False  # Rebind quantized Parameters; Torch 2.7 has no shallow-copy dispatch.
        return compatible(old,new)
    torch._has_compatible_shallow_copy_type=quantized_copy_compatible
    request = json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))
    target = Path(request['output']).resolve()
    if not target.is_relative_to(ROOT) or target.suffix != '.wav':
        raise ValueError('Soundtrack output must stay inside this project')
    if not torch.cuda.is_available():
        raise RuntimeError('The isolated ACE-Step CUDA runtime cannot access the GPU')
    torch.set_num_threads(2)
    class LocalMusicHandler(AceStepHandler):
        _quant_cache_loaded=False

        def _apply_dit_quantization(self,quantization):
            if not self._quant_cache_loaded:
                super()._apply_dit_quantization(quantization)

        @contextmanager
        def _load_model_context(self,model_name):
            if model_name=='text_encoder':
                # Keep the 0.6B encoder on CPU: avoid Windows CUDA transfer faults
                # and reserve the laptop's 4 GB VRAM for music diffusion/decoding.
                if self.text_encoder is None:
                    self._load_text_encoder_and_tokenizer(checkpoint_dir=str(ROOT/'models/ace-step'),device='cpu')
                try:yield
                finally:
                    # The encoder is unnecessary during diffusion. Release its CPU
                    # weights too: Windows GPU allocations consume system commit.
                    self.text_encoder=None
                    import gc
                    gc.collect()
                    self._release_system_memory()
            else:
                with super()._load_model_context(model_name):yield

        def infer_text_embeddings(self,ids):
            with torch.inference_mode():
                output=self.text_encoder(input_ids=ids.to('cpu'),lyric_attention_mask=None).last_hidden_state
            return output.to(device=self.device,dtype=self.dtype)

        def infer_lyric_embeddings(self,ids):
            with torch.inference_mode():output=self.text_encoder.embed_tokens(ids.to('cpu'))
            return output.to(device=self.device,dtype=self.dtype)

        def _load_main_model_from_checkpoint(self,**kwargs):
            # Force empty/meta initialization before loading the 2B checkpoint.
            # The default Windows path transiently allocates a full FP32 model.
            from transformers import AutoModel,AutoConfig
            from accelerate import init_empty_weights
            from unittest.mock import patch
            import hashlib
            source=json.loads((ROOT/'models/ace-step/model-source.json').read_text())
            identity={'version':1,'source_revision':source['revision'],'torch':torch.__version__,'quantization':'int8_weight_only'}
            cached=json.loads(QUANT_META.read_text()) if QUANT_META.is_file() else {}
            valid=QUANT_FILE.is_file() and all(cached.get(k)==v for k,v in identity.items())
            if valid:
                with QUANT_FILE.open('rb') as f:valid=hashlib.file_digest(f,'sha256').hexdigest()==cached.get('sha256')
            if not valid and '--build-cache' not in sys.argv:
                raise RuntimeError('The low-memory INT8 cache must be built before music generation')
            original=AutoModel.from_pretrained
            def load(*args,**options):
                if valid:
                    config=AutoConfig.from_pretrained(args[0],trust_remote_code=True)
                    config._attn_implementation=options.get('attn_implementation','sdpa')
                    with init_empty_weights():
                        model=AutoModel.from_config(config,trust_remote_code=True,torch_dtype=self.dtype)
                    state=torch.load(QUANT_FILE,map_location='cpu',mmap=True,weights_only=False)
                    model.load_state_dict(state,strict=True,assign=True)
                    self._quant_cache_loaded=True
                    print('Loaded memory-mapped INT8 music model',flush=True)
                    return model
                options.update(low_cpu_mem_usage=True,device_map={'':'cpu'},torch_dtype=self.dtype)
                options.pop('dtype',None)
                return original(*args,**options)
            with patch.object(AutoModel,'from_pretrained',side_effect=load):
                result=super()._load_main_model_from_checkpoint(**kwargs)
            if not valid:
                QUANT_DIR.mkdir(parents=True,exist_ok=True)
                staging=QUANT_FILE.with_suffix('.building')
                torch.save(self.model.state_dict(),staging)
                staging.replace(QUANT_FILE)
                with QUANT_FILE.open('rb') as f:sha=hashlib.file_digest(f,'sha256').hexdigest()
                QUANT_META.write_text(json.dumps({**identity,'sha256':sha,'bytes':QUANT_FILE.stat().st_size}),encoding='utf-8')
                print('INT8_MUSIC_CACHE_READY',flush=True)
            if '--build-cache' in sys.argv:raise SystemExit(0)
            return result
        def _ensure_models_present(self, *, checkpoint_path, config_path, prefer_source, vae_variant=None):
            # Upstream's main-model check also requires the unused 1.7B LM.
            # Validate exactly the components used by this offline DiT-only worker.
            for component in (config_path,'vae','Qwen3-Embedding-0.6B'):
                folder=checkpoint_path/component
                if not folder.is_dir() or not any(folder.rglob('*.safetensors')):
                    return f'Missing local music component: {component}', False
            return None
    handler = LocalMusicHandler()
    message, ok = handler.initialize_service(project_root=str(ROOT/'.tools/ace-step'),
        config_path='acestep-v15-turbo', device='cuda', use_flash_attention=False,
        compile_model=False, offload_to_cpu=True, offload_dit_to_cpu=True,
        quantization='int8_weight_only', use_mlx_dit=False)
    if not ok:
        raise RuntimeError(message)
    if handler.quantization != 'int8_weight_only':
        raise RuntimeError('INT8 is required on this 4 GB GPU; refusing an unquantized fallback')
    import numpy as np
    duration=float(request['duration']);overlap=2.
    parts=max(1,math.ceil((duration-overlap)/58))
    part_duration=(duration+(parts-1)*overlap)/parts
    sections=[];records=[];rate=48000
    progress_path=target.parent/'ace-sections.json'
    fingerprint=hashlib.sha256(json.dumps(request,sort_keys=True).encode()).hexdigest()
    progress=json.loads(progress_path.read_text()) if progress_path.is_file() else {}
    saved=progress.get('sections',[]) if progress.get('fingerprint')==fingerprint else []
    for index in range(parts):
        seed=(int(request['seed'])+index*1009) % (2**31)
        prompt=request['prompt']
        if parts>1:prompt=prompt[:440]+f' Section {index+1}/{parts}, same mood and key, evolving arrangement.'
        previous=next((r for r in saved if r.get('section')==index and r.get('seed')==seed),None)
        source=Path(previous['path']).resolve() if previous else None
        reusable=source and source.is_relative_to(ROOT) and source.is_file() and hashlib.sha256(source.read_bytes()).hexdigest()==previous.get('sha256')
        if reusable:
            print(f'Resuming verified musical section {index+1}/{parts}',flush=True)
        else:
            if handler.text_encoder is None:
                handler._load_text_encoder_and_tokenizer(checkpoint_dir=str(ROOT/'models/ace-step'),device='cpu')
            params = GenerationParams(caption=prompt, lyrics='[Instrumental]',
                instrumental=True, duration=part_duration, bpm=request.get('bpm',84), keyscale=request.get('key_scale','D Major'),
                timesignature='4', vocal_language='unknown', thinking=False,
                use_cot_caption=False, use_cot_language=False, use_cot_metas=False,
                inference_steps=8, seed=seed)
            config = GenerationConfig(batch_size=1,use_random_seed=False,seeds=[seed],audio_format='wav')
            result=generate_music(handler,None,params,config,save_dir=str(target.parent/'ace-generated'))
            if not result.success or not result.audios:raise RuntimeError(result.error or result.status_message)
            source=Path(result.audios[0]['path'])
        values,sample_rate=sf.read(source,always_2d=True,dtype='float32')
        if sample_rate!=rate or len(values)/rate<part_duration*.95 or not np.isfinite(values).all() or np.max(np.abs(values))<1e-5:
            raise RuntimeError('ACE-Step produced invalid, short or silent audio')
        # Catch a nearly unchanging tone instead of treating it as a finished score.
        mono=values.mean(axis=1)[::4];n=2048;hop=1024
        spectra=[]
        for a in range(0,len(mono)-n,hop):
            spec=np.abs(np.fft.rfft(mono[a:a+n]*np.hanning(n)))
            spectra.append(spec/max(1e-8,spec.sum()))
        if len(spectra)>3:
            spectral=np.asarray(spectra);flux=float(np.mean(np.abs(np.diff(spectral,axis=0)).sum(axis=1)))
            if flux<.012:raise RuntimeError('Generated music is too static; refusing a drone-like soundtrack. Retry with a new seed.')
        sections.append(values)
        records.append({'section':index,'seed':seed,'duration':len(values)/rate,'path':str(source),
            'sha256':hashlib.sha256(source.read_bytes()).hexdigest()})
        progress_path.write_text(json.dumps({'fingerprint':fingerprint,'sections':records},indent=2),encoding='utf-8')
    values=sections[0]
    for section in sections[1:]:
        length=min(round(overlap*rate),len(values),len(section))
        ramp=np.linspace(0,1,length,dtype=np.float32)[:,None]
        blend=values[-length:]*(1-ramp)+section[:length]*ramp
        values=np.concatenate((values[:-length],blend,section[length:]))
    desired=round(duration*rate)
    values=values[:desired]
    if len(values)<desired:values=np.pad(values,((0,desired-len(values)),(0,0)))
    staging = target.with_suffix('.part.wav')
    sf.write(staging,values,rate,subtype='FLOAT')
    staging.replace(target)
    metadata = {**request, 'provider':'ACE-Step 1.5', 'sample_rate':rate,
        'actual_duration':len(values)/rate, 'instrumental':True,'sections':records,
        'profile':'2B turbo / INT8 / CPU offload / no LM / batch 1'}
    source_file=ROOT/'models/ace-step/model-source.json'
    metadata['model_source']=json.loads(source_file.read_text()) if source_file.exists() else None
    target.with_suffix('.json').write_text(json.dumps(metadata, indent=2), encoding='utf-8')
    print('ACE_MUSIC_VERIFIED', target, flush=True)


if __name__ == '__main__':
    main()
