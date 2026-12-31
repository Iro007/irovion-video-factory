#!/usr/bin/env python3
import asyncio, os, subprocess, time
import soundfile as sf
import edge_tts
import espeakng_loader
from kokoro_onnx import Kokoro, EspeakConfig

TEXT = (
    'Si vaciamos el lago de Maracaibo y lo llenamos solo con agua del río Orinoco, '
    '¿cuánto tiempo tardaría? El lago guarda doscientos ochenta kilómetros cúbicos de agua. '
    'El Orinoco descarga en promedio treinta y nueve mil metros cúbicos por segundo. '
    'Al hacer la división, el lago entero se llena en unos ochenta y tres días, menos de tres meses.'
)

OUT_DIR = '/workspace/irovion-video-factory/samples'
os.makedirs(OUT_DIR, exist_ok=True)

# 1. Edge TTS es-VE-SebastianNeural
async def gen_edge():
    t0 = time.time()
    out_mp3 = os.path.join(OUT_DIR, 'voz_edge_sebastian.mp3')
    comm = edge_tts.Communicate(TEXT, 'es-VE-SebastianNeural', rate='+4%')
    await comm.save(out_mp3)
    print(f'edge-tts done in {time.time()-t0:.2f}s -> {out_mp3}')

# 2. Kokoro ONNX Spanish (em_alex)
def gen_kokoro():
    t0 = time.time()
    cfg = EspeakConfig(lib_path=espeakng_loader.get_library_path(), data_path=espeakng_loader.get_data_path())
    k = Kokoro(
        '/workspace/irovion-video-factory/cache/kokoro/kokoro-v1.0.onnx',
        '/workspace/irovion-video-factory/cache/kokoro/voices-v1.0.bin',
        espeak_config=cfg,
    )
    voices = [v for v in k.get_voices() if v.startswith(('ef_', 'em_'))]
    print('Kokoro Spanish voices:', voices)
    voice = 'em_alex' if 'em_alex' in voices else (voices[0] if voices else 'ef_dora')
    samples, sr = k.create(TEXT, voice=voice, speed=1.05, lang='es')
    wav_tmp = os.path.join(OUT_DIR, 'voz_kokoro.tmp.wav')
    out_mp3 = os.path.join(OUT_DIR, 'voz_kokoro.mp3')
    sf.write(wav_tmp, samples, sr)
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', wav_tmp, '-c:a', 'libmp3lame', '-b:a', '192k', out_mp3], check=True)
    os.remove(wav_tmp)
    print(f'kokoro ({voice}) done in {time.time()-t0:.2f}s -> {out_mp3}, sr={sr}, dur={len(samples)/sr:.2f}s')

asyncio.run(gen_edge())
gen_kokoro()