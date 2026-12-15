.PHONY: test demo grafico serve assets check clean

test:
	python3 -m unittest discover -s tests -v

demo:
	./bin/ara802 demo

grafico:
	./bin/ara802 grafico assets/grafico.svg

serve:
	./bin/ara802 serve

assets:
	python3 tools/make_assets.py

check: test
	./bin/ara802 grafico /tmp/grafico-802.svg
	diff assets/grafico.svg /tmp/grafico-802.svg

clean:
	find . -name __pycache__ -type d -exec rm -rf {} + 2>/dev/null || true
