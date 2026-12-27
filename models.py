"""Local CPU inference for retrieval, ranking and short answers."""
import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer

from download_models import ROOT


def network(folder, name="model"):
    options = ort.SessionOptions()
    options.intra_op_num_threads = 2
    return ort.InferenceSession(str(folder / f"{name}_quantized.onnx"), options,
                                providers=["CPUExecutionProvider"])


class Models:
    def __init__(self):
        self.embedder, self.embed_tokens = self.load("all-MiniLM-L6-v2")
        self.ranker, self.rank_tokens = self.load("ms-marco-MiniLM-L-6-v2")
        folder = ROOT / "flan-t5-small"
        self.reader = Tokenizer.from_file(str(folder / "tokenizer.json"))
        self.reader.enable_truncation(max_length=512)
        self.encoder = network(folder, "encoder_model")
        self.decoder = network(folder, "decoder_model")

    @staticmethod
    def load(name):
        folder = ROOT / name
        tokens = Tokenizer.from_file(str(folder / "tokenizer.json"))
        tokens.enable_padding()
        tokens.enable_truncation(max_length=256)
        return network(folder), tokens

    @staticmethod
    def run(model, tokens):
        features = {
            "input_ids": np.array([t.ids for t in tokens], dtype=np.int64),
            "attention_mask": np.array([t.attention_mask for t in tokens], dtype=np.int64),
            "token_type_ids": np.array([t.type_ids for t in tokens], dtype=np.int64),
        }
        output = model.run(None, {i.name: features[i.name] for i in model.get_inputs()})[0]
        return output, features["attention_mask"]

    def embed(self, texts):
        batches = []
        for start in range(0, len(texts), 24):
            tokens = self.embed_tokens.encode_batch(texts[start:start + 24])
            hidden, mask = self.run(self.embedder, tokens)
            # Average only real tokens, then normalize for cosine search.
            pooled = (hidden * mask[:, :, None]).sum(axis=1) / mask.sum(axis=1, keepdims=True)
            batches.append(pooled / np.linalg.norm(pooled, axis=1, keepdims=True))
        return np.vstack(batches).astype(np.float32)

    def rank(self, question, texts):
        pairs = self.rank_tokens.encode_batch([(question, text) for text in texts])
        scores, _ = self.run(self.ranker, pairs)
        return scores.ravel()

    def generate(self, question, passage):
        prompt = f"Answer the question using only the context.\nContext: {passage}\nQuestion: {question}\nAnswer:"
        ids = np.array([self.reader.encode(prompt).ids], dtype=np.int64)
        mask = np.ones_like(ids)
        hidden = self.encoder.run(None, {"input_ids": ids, "attention_mask": mask})[0]
        output = [0]  # T5 starts decoding with the padding token.
        for _ in range(40):
            inputs = {"input_ids": np.array([output], dtype=np.int64),
                      "encoder_hidden_states": hidden, "encoder_attention_mask": mask}
            logits = self.decoder.run(None, inputs)[0]
            token = int(logits[0, -1].argmax())
            if token == 1:
                break
            output.append(token)
        return self.reader.decode(output[1:]).strip()
