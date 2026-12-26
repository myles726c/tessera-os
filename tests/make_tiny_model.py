"""Make a tiny random-weight model: its answers are nonsense, but it exercises the whole engine."""
import sys, numpy as np, gguf
src, dst = sys.argv[1:]
r = gguf.GGUFReader(src); w = gguf.GGUFWriter(dst, "qwen2")
for k, f in r.fields.items():
    if k.startswith("tokenizer."):
        t = f.types[0]; w.add_key_value(k, f.contents(), t, f.types[-1] if t == gguf.GGUFValueType.ARRAY else None)
n = len(r.fields["tokenizer.ggml.tokens"].data); d, h, ff = 64, 4, 128
w.add_context_length(8192); w.add_embedding_length(d); w.add_block_count(1); w.add_feed_forward_length(ff)
w.add_head_count(h); w.add_head_count_kv(h); w.add_layer_norm_rms_eps(1e-6); w.add_rope_freq_base(1e6)
w.add_chat_template("{% for m in messages %}<|im_start|>{{m.role}}\n{{m.content}}<|im_end|>\n{% endfor %}<|im_start|>assistant\n") if "tokenizer.chat_template" not in r.fields else None
g = np.random.default_rng(1); t = lambda *s: g.normal(0, .05, s).astype(np.float16)
w.add_tensor("token_embd.weight", t(n, d)); w.add_tensor("output_norm.weight", np.ones(d, np.float32))
b = "blk.0."
for q in "qkv": w.add_tensor(f"{b}attn_{q}.weight", t(d, d)); w.add_tensor(f"{b}attn_{q}.bias", np.zeros(d, np.float32))
w.add_tensor(b + "attn_output.weight", t(d, d)); w.add_tensor(b + "attn_norm.weight", np.ones(d, np.float32)); w.add_tensor(b + "ffn_norm.weight", np.ones(d, np.float32))
w.add_tensor(b + "ffn_gate.weight", t(ff, d)); w.add_tensor(b + "ffn_up.weight", t(ff, d)); w.add_tensor(b + "ffn_down.weight", t(d, ff))
w.write_header_to_file(); w.write_kv_data_to_file(); w.write_tensors_to_file(); w.close()
