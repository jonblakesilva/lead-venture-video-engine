import argparse,subprocess
p=argparse.ArgumentParser();p.add_argument('input');p.add_argument('output');a=p.parse_args()
subprocess.run(['ffmpeg','-n','-i',a.input,'-map','0:v:0','-map','0:a:0','-c:v','copy','-af','loudnorm=I=-16:TP=-1.5:LRA=11','-c:a','aac','-b:a','192k',a.output],check=True)
