# Translate run 2026-12-05 19:45 UTC — 39-steps
result: failure

## ch2.log
```
               total        used        free      shared  buff/cache   available
Mem:           15983        1052        8095          44        7224       14930
Swap:           3071           0        3071
...
- configuration_indictrans.py
. Make sure to double-check they do not contain any added malicious code. To avoid downloading new versions of the code file, you can pin a revision.
A new version of the following files was downloaded from https://huggingface.co/ai4bharat/indictrans2-indic-en-1B:
- modeling_indictrans.py
. Make sure to double-check they do not contain any added malicious code. To avoid downloading new versions of the code file, you can pin a revision.
round-trip checker loaded: ai4bharat/indictrans2-indic-en-1B
models loaded in 14s, memory used 1.9 GB
resuming after 1 paragraphs
    eng_Latn->tam_Taml batch 1: 4 sents x1, 17.2s, out len 37
    tam_Taml->eng_Latn batch 1: 4 sents x1, 8.4s, out len 40
    eng_Latn->tam_Taml batch 1: 1 sents x4, 6.4s, out len 21
Timeout (0:10:00)!
Thread 0x0000794f4a0516c0 (most recent call first):
  File "/opt/hostedtoolcache/Python/3.11.18/x64/lib/python3.11/threading.py", line 331 in wait
  File "/opt/hostedtoolcache/Python/3.11.18/x64/lib/python3.11/threading.py", line 629 in wait
  File "/opt/hostedtoolcache/Python/3.11.18/x64/lib/python3.11/site-packages/tqdm/_monitor.py", line 69 in run
  File "/opt/hostedtoolcache/Python/3.11.18/x64/lib/python3.11/threading.py", line 1045 in _bootstrap_inner
  File "/opt/hostedtoolcache/Python/3.11.18/x64/lib/python3.11/threading.py", line 1002 in _bootstrap

Thread 0x0000794f81a34b80 (most recent call first):
  File "/opt/hostedtoolcache/Python/3.11.18/x64/lib/python3.11/threading.py", line 327 in wait
  File "/opt/hostedtoolcache/Python/3.11.18/x64/lib/python3.11/queue.py", line 171 in get
  File "/home/runner/work/Sharedchapter/Sharedchapter/pipeline/translate.py", line 113 in run
  File "/home/runner/work/Sharedchapter/Sharedchapter/pipeline/translate.py", line 140 in translate_checked
  File "/home/runner/work/Sharedchapter/Sharedchapter/pipeline/translate.py", line 169 in <module>
```
