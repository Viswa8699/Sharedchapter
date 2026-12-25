model mradermacher/sarvam-translate-GGUF/sarvam-translate.Q8_0.gguf ready in 0s
llama_kv_cache_iswa: using full-size SWA cache (ref: https://github.com/ggml-org/llama.cpp/pull/13194#issuecomment-2868343055)
442 empty tokens forbidden (scan 0s)
chapter 4: 2 paragraphs, 0 already done
  para 1/2: 16 words -> 29 tokens in 4s (6.8 tok/s), total 0.1 min
  para 2/2: 618 words -> 946 tokens in 147s (6.4 tok/s), total 2.6 min
done chapter 4: 2 paragraphs, complete=True, 2.6 min
model mradermacher/sarvam-translate-GGUF/sarvam-translate.Q8_0.gguf ready in 0s
llama_kv_cache_iswa: using full-size SWA cache (ref: https://github.com/ggml-org/llama.cpp/pull/13194#issuecomment-2868343055)
442 empty tokens forbidden (scan 0s)
chapter 5: 1 paragraphs, 0 already done
  para 1/1: 1017 words -> 1533 tokens in 246s (6.2 tok/s), total 4.1 min
done chapter 5: 1 paragraphs, complete=True, 4.1 min
model mradermacher/sarvam-translate-GGUF/sarvam-translate.Q8_0.gguf ready in 0s
llama_kv_cache_iswa: using full-size SWA cache (ref: https://github.com/ggml-org/llama.cpp/pull/13194#issuecomment-2868343055)
442 empty tokens forbidden (scan 1s)
chapter 6: 2 paragraphs, 0 already done
  para 1/2: 394 words -> 584 tokens in 144s (4.1 tok/s), total 2.4 min
  para 2/2: 99 words -> 145 tokens in 35s (4.2 tok/s), total 3.0 min
done chapter 6: 2 paragraphs, complete=True, 3.0 min
model mradermacher/sarvam-translate-GGUF/sarvam-translate.Q8_0.gguf ready in 14s
llama_kv_cache_iswa: using full-size SWA cache (ref: https://github.com/ggml-org/llama.cpp/pull/13194#issuecomment-2868343055)
442 empty tokens forbidden (scan 1s)
    broken letters, retrying
    broken letters, retrying
chapter 7: 2 paragraphs, 0 already done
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
