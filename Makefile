# Arquivo de configuração do Makefile para facilitar a execução de testes no ambiente Docker.
# comando: make test 					-> executa todos os testes do projeto
# comando: make test fast 				-> executa todos os testes com --keepdb (mantém o banco de dados entre os testes, acelerando a execução)
# comando: make test APP=app_name 		-> executa todos os testes de um app específico
# comando: make test-fast APP=app_name 	-> executa todos os testes de um app específico com --keepdb

CONTAINER_NAME=djangoapp
APP=

.PHONY: test test-fast

test:
	docker compose exec $(CONTAINER_NAME) python manage.py test $(if $(APP),$(APP).tests,) --settings=store.settings_test

test-fast:
	docker compose exec $(CONTAINER_NAME) python manage.py test $(if $(APP),$(APP).tests,) --settings=store.settings_test --keepdb
