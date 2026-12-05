# Translate run 2026-12-05 11:47 UTC — 39-steps
result: failure

## ch1.log
```
HF_TOKEN set: yes
chapter 1: 'The Man Who Died', 3 paragraphs, 210 words
HF LOGIN FAILED (token wrong/expired): HTTPError Invalid user token. The token from HF_TOKEN environment variable is invalid. Note that HF_TOKEN takes precedence over `hf auth login`.
...

Traceback (most recent call last):
  File "/home/runner/work/Sharedchapter/Sharedchapter/pipeline/translate.py", line 70, in <module>
    tok = AutoTokenizer.from_pretrained(a.model, trust_remote_code=True)
          ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/opt/hostedtoolcache/Python/3.11.18/x64/lib/python3.11/site-packages/transformers/models/auto/tokenization_auto.py", line 877, in from_pretrained
    config = AutoConfig.from_pretrained(
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/opt/hostedtoolcache/Python/3.11.18/x64/lib/python3.11/site-packages/transformers/models/auto/configuration_auto.py", line 1017, in from_pretrained
    config_dict, unused_kwargs = PretrainedConfig.get_config_dict(pretrained_model_name_or_path, **kwargs)
                                 ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/opt/hostedtoolcache/Python/3.11.18/x64/lib/python3.11/site-packages/transformers/configuration_utils.py", line 574, in get_config_dict
    config_dict, kwargs = cls._get_config_dict(pretrained_model_name_or_path, **kwargs)
                          ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/opt/hostedtoolcache/Python/3.11.18/x64/lib/python3.11/site-packages/transformers/configuration_utils.py", line 633, in _get_config_dict
    resolved_config_file = cached_file(
                           ^^^^^^^^^^^^
  File "/opt/hostedtoolcache/Python/3.11.18/x64/lib/python3.11/site-packages/transformers/utils/hub.py", line 421, in cached_file
    raise EnvironmentError(
OSError: You are trying to access a gated repo.
Make sure to have access to it at https://huggingface.co/ai4bharat/indictrans2-en-indic-1B.
401 Client Error. (Request ID: Root=1-6b13f9c6-31943693621ebb174c03c816;854d34c5-0442-4440-9935-b76cb0d64253)

Cannot access gated repo for url https://huggingface.co/ai4bharat/indictrans2-en-indic-1B/resolve/main/config.json.
Access to model ai4bharat/indictrans2-en-indic-1B is restricted. You must have access to it and be authenticated to access it. Please log in.
```
