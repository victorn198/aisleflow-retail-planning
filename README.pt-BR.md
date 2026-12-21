# AisleFlow | Planejamento de varejo

**Qual falta de estoque merece ação primeiro?** Uma loja com saldo zero **confirmado** e vendas recentes pode precisar de reposição. Um saldo negativo ou não confirmado pede primeiro uma contagem. O painel mostra como separar essas decisões usando vendas históricas e uma fotografia do estoque, não dados de um ERP em tempo real.

**[Abrir o painel interativo](https://aisleflow-retail-planning.pages.dev/)** · [Ver dois exemplos com as contas](docs/DEMO_GUIDE.md#dois-saldos-duas-decisões) · [English](README.md)

O endereço público abre a versão implantada. A captura abaixo é histórica e não comprova as contagens revisadas de estoque. Para conferir mudanças desta branch, rode a demo local: um commit no Git não é publicação na Cloudflare.

![Comando Operacional: análise de vendas, recorte de planejamento e exceções](docs/images/pt/overview.png)

## Em um minuto

1. Em **Comando Operacional**, selecione **30 dias**, sem restringir divisão, loja ou canal. De 26/03 a 24/04/2026, as vendas somaram **US$ 659.113**, queda de **37,4%** ante **US$ 1.053.127** nos 30 dias anteriores. O período é o fim da base histórica, não os 30 dias anteriores a hoje. [Leitura analítica e ressalvas](docs/ANALYSIS_READOUT.pt-BR.md).
2. Em **Risco de Estoque**, diferencie o saldo negativo do saldo sem confirmação que aparecia como zero na versão anterior dos dados. Nenhum dos dois comprova ruptura. [Dois exemplos por loja e produto](docs/DEMO_GUIDE.md#dois-saldos-duas-decisões).
3. No **Simulador de Reposição**, altere as premissas de cobertura. A fonte não informa prazo do fornecedor, lote mínimo nem meta de serviço. O resultado **não é ordem de compra nem economia comprovada**.

## Evidências do projeto

| Pergunta | Onde conferir |
| --- | --- |
| Vale adotar um modelo de previsão mais complexo? | Para a [próxima data observada de vendas](public/data/forecast_evaluation.json), a tendência linear não superou a média móvel em RMSE nos 270 testes temporais. Para [28 dias corridos](public/data/forecast_horizon28.json), repetir a semana anterior venceu a média nas três janelas finais (WAPE de 36,43% contra 46,16%). O modelo do painel não mudou. |
| O que representa cada linha? | Os [dados publicados](public/data/) incluem 123.928 linhas no resumo diário de vendas e 50.447 posições loja–produto no estoque. Período e canal descrevem vendas; o estoque é uma fotografia, não um histórico por canal. |
| Como conferir os cálculos? | [Auditoria de dados](docs/DATA_AUDIT.md), [catálogo de métricas](docs/METRIC_CATALOG.md) e [contrato do painel](src/CONTEXT.md). Valores negativos podem ser devoluções ou ajustes; o mart diário não identifica cada evento original. |

## Executar o painel localmente

Com Node.js 22.12+ e npm, execute na raiz do repositório:

```bash
npm ci
npm run dev
```

Abra o endereço local mostrado pelo Vite. Os arquivos Parquet e JSON preparados já estão no Git: **não é preciso instalar Python, baixar os CSVs originais, ter conta na nuvem ou iniciar um banco servidor para abrir a demo**. Para testar o frontend, use `npm test`; para gerar o pacote de produção, `npm run build`.

**Para reconstruir ou auditar os dados:** siga o [contrato do pipeline](pipeline/CONTEXT.md). Python e DuckDB produzem os Parquets e o JSON a partir dos CSVs. No navegador, DuckDB-WASM consulta as tabelas e React/ECharts exibem os resultados. O [modelo dbt](models/mart_inventory_risk.sql) é uma projeção separada, não a etapa que grava os Parquets do painel.

[Guia do dashboard](docs/DASHBOARD_GUIDE.pt-BR.md) · [Revisão de qualidade](docs/DASHBOARD_QUALITY_REVIEW.md) · [Mapa para contribuidores](CONTEXT.md)

**Fonte:** Jimmy Smith, [Retail Transactions and Stocks Data, versão 1](https://data.mendeley.com/datasets/27x8mjm8k4/1), DOI `10.17632/27x8mjm8k4.1`, CC BY 4.0. A amostra cobre 40 lojas e 2.326 produtos. Os arquivos brutos não estão no Git.
