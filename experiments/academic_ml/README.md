# Laboratório acadêmico de visão computacional

Módulo experimental independente da aplicação Django. Não altera o detector de produção nem instala dependências adicionais nesta etapa.

## Estado
- Implementado: métricas de contagem de detecções (precisão, recall e F1), com testes unitários.
- Pendente: dataset independente, treinamento, avaliação mAP e comparação controlada com YOLOX.

## Execução
```sh
cd experiments/academic_ml
python -m unittest -v
```

## Protocolo experimental
Separar imagens por origem antes de gerar aumentos, impedindo vazamento entre treino, validação e teste. Registrar licença, origem, classes, semente e versões. Ajustar hiperparâmetros apenas na validação. Comparar modelos no mesmo teste congelado, com categorias e critérios de IoU equivalentes. Reportar precisão, recall, F1, AP50 e mAP50:95, tempo de inferência e limitações. Não confundir F1 de contagens com mAP. Não redistribuir imagens sem licença. Não usar dados de usuários. Nenhum treinamento ou resultado de modelo foi realizado nesta etapa.
