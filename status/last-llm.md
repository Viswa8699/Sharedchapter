model mradermacher/sarvam-translate-GGUF/sarvam-translate.Q8_0.gguf ready in 0s
llama_kv_cache_iswa: using full-size SWA cache (ref: https://github.com/ggml-org/llama.cpp/pull/13194#issuecomment-2868343055)
442 empty tokens forbidden (scan 0s)
chapter 16: 2 paragraphs, 0 already done
  para 1/2: 254 words -> 424 tokens in 84s (5.0 tok/s), total 1.4 min
  para 2/2: 1356 words -> 2071 tokens in 470s (4.4 tok/s), total 9.3 min
done chapter 16: 2 paragraphs, complete=True, 9.3 min
model mradermacher/sarvam-translate-GGUF/sarvam-translate.Q8_0.gguf ready in 0s
llama_kv_cache_iswa: using full-size SWA cache (ref: https://github.com/ggml-org/llama.cpp/pull/13194#issuecomment-2868343055)
442 empty tokens forbidden (scan 0s)
    broken letters, retrying
    broken letters, retrying
chapter 31: 2 paragraphs, 0 already done
decode: failed to find a memory slot for batch of size 1
Traceback (most recent call last):
  File "/home/runner/work/Sharedchapter/Sharedchapter/pipeline/llm_translate.py", line 155, in <module>
    ta, n = translate(p, [s_["en"] for s_ in work["paras"][i - 1]])
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/home/runner/work/Sharedchapter/Sharedchapter/pipeline/llm_translate.py", line 127, in translate
    t, n = ask(text, 0.01)
           ^^^^^^^^^^^^^^^
  File "/home/runner/work/Sharedchapter/Sharedchapter/pipeline/llm_translate.py", line 81, in ask
    for t in llm.generate(toks, temp=temp, top_k=40, top_p=0.95, repeat_penalty=1.0, reset=True,
  File "/opt/hostedtoolcache/Python/3.11.18/x64/lib/python3.11/site-packages/llama_cpp/llama.py", line 978, in generate
    self.eval(tokens)
  File "/opt/hostedtoolcache/Python/3.11.18/x64/lib/python3.11/site-packages/llama_cpp/llama.py", line 681, in eval
    self._ctx.decode(self._batch)
  File "/opt/hostedtoolcache/Python/3.11.18/x64/lib/python3.11/site-packages/llama_cpp/_internals.py", line 334, in decode
    raise RuntimeError(f"llama_decode returned {return_code}")
RuntimeError: llama_decode returned 1
