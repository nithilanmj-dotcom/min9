# Developer notes / MVP boundaries

This starter has four boundaries that are deliberate:

1. H3 inference is delegated to ComfyUI's native official model implementation. The Studio does not implement a replacement sampler or download a model file.
2. The official H3 workflow JSON is user-exported from the current Template Library and mapped by actual API node IDs. This avoids stale guessed graph IDs.
3. The screenplay is read-only; the user authors all scene/shot instructions. Prompt compilation is deterministic text composition, not a generative story agent.
4. The first version is a single-machine sequential queue. It is appropriate for controlled testing and small production batches; a production-ready feature studio would add persistent job workers, a relational database, process locking, resumable job leases, storage quota checks, remote GPU workers, richer timeline editing, scene-level review UI, and full test coverage against the exact installed ComfyUI template.

## Current limits to resolve before full production

- Prompt mapping supports configured widget fields in an API-format workflow; complex subgraphs may need an updated mapping for a given ComfyUI release.
- Image uploads are handled via ComfyUI's upload API. Video/audio references are copied into a configured ComfyUI input directory; the graph must contain the correct native loaders.
- The app discovers output paths using ComfyUI history. Some custom output nodes may need custom output metadata handling.
- Film assembly is hard-cut concatenation. It does not create artistic transitions or do advanced mixing.
- The code includes unit tests for core calculations, hashing, prompt preservation and API workflow binding. It has not been tested against a live H3 model/GPU in this environment.
