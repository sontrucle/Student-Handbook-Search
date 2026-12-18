.PHONY: up down logs eval holdout test ingest

up:        ## build and start web, api and the ingest job
	docker compose up -d --build
	@echo "\n  UI   http://localhost:$${WEB_PORT:-8080}\n  API  http://localhost:$${API_PORT:-8000}/api/docs\n"

down:
	docker compose down

logs:
	docker compose logs -f api web

ingest:    ## rebuild the index after editing data/handbooks or data/sources.yaml
	docker compose run --rm ingest && docker compose restart api

eval:      ## run the tuned evaluation set against the running api
	docker compose --profile eval run --rm --build eval

holdout:   ## run the held-out set (never used for tuning)
	docker compose --profile eval run --rm eval python /run_eval.py --cases /eval/holdout.yaml --out /eval/results/holdout --min-score 0

test:      ## unit + API tests in a throwaway container
	docker run --rm -v "$$PWD":/w -w /w python:3.12-slim sh -c \
	  "pip install -q -r requirements-dev.txt && python -m pytest -q -p no:cacheprovider"
