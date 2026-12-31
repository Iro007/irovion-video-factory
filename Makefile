PYTHON := .venv/bin/python
PYTHONPATH := src
TOPIC ?= orinoco-lago-maracaibo
REFS ?= https://www.youtube.com/watch?v=AKehU1_amE8,https://www.youtube.com/watch?v=FmfvPk8mBkg,https://www.youtube.com/watch?v=lykQqBb253A,https://www.youtube.com/watch?v=2BABZ6kVXu4
SCRIPT ?= scripts/orinoco_maracaibo_script.json
TTS ?= edge

.PHONY: episode ab-voice clean-tmp

episode:
	PYTHONPATH=$(PYTHONPATH) $(PYTHON) -m factory run --slug $(TOPIC) --refs "$(REFS)" --script-file $(SCRIPT) --tts-engine $(TTS)

ab-voice:
	$(PYTHON) scripts/ab_voice_test.py

clean-tmp:
	rm -rf tmp/*
