import argparse,json
from pathlib import Path
def main():
 p=argparse.ArgumentParser();p.add_argument('input');p.add_argument('output');p.add_argument('--model',default='small');a=p.parse_args()
 from faster_whisper import WhisperModel
 model=WhisperModel(a.model,device='cpu',compute_type='int8')
 segments,info=model.transcribe(a.input,word_timestamps=True,vad_filter=True)
 words=[{'text':w.word.strip(),'start':w.start,'end':w.end} for s in segments for w in (s.words or [])]
 Path(a.output).write_text(json.dumps({'language':info.language,'words':words},indent=2),encoding='utf-8')
if __name__=='__main__':main()
