# Optional Azure upgrade
For the incremental ADF and Databricks starter and Power BI handoff, see RUNBOOK.md. The older medallion notebook is an overwrite example.

This folder is a learning guide and starter code, not a deployed or tested Azure service. The main project has already been tested locally. Use the local version first.

## Architecture

Raw CSV -> Azure Data Factory copy -> ADLS Gen2 raw -> Databricks PySpark
-> Delta Bronze / Silver / Gold -> forecasting -> forecast CSV / Azure SQL -> Power BI.

## Steps (after you are comfortable locally)

1. Create a dedicated project resource group and a small budget alert. Check expected charges before creating resources. Budget alerts notify; they do not necessarily stop charges.
2. Create an Azure Storage account with hierarchical namespace enabled (ADLS Gen2). Create a container and upload the raw CSV to an incoming path. Use managed identity/RBAC rather than embedding keys.
3. Create Azure Data Factory. Configure linked service and source/sink datasets for ADLS; use Copy activity to move the incoming CSV into the raw folder. Set a manual trigger initially.
4. Create an Azure Databricks workspace, give the compute an authorized storage connection, import the included notebook source and set its widgets to your own storage paths. Make sure you are permitted to write to those paths. Run it interactively first. It writes Delta Bronze, Silver and Gold tables.
5. Add a Databricks Notebook activity after the ADF Copy activity. Pass the raw file and Delta output base path as parameters. Monitor status and row counts. Move to scheduled triggers only after manual runs succeed.
6. Export the Gold daily sales to CSV locally or adapt forecast.py to train from your authorized Delta table in Databricks. Keep its rolling holdout and baseline unchanged. In the production pipeline, store forecast outputs in a separate forecast table and use monitored scheduled jobs.
7. Load forecast.csv in Power BI, or serve the forecast from Azure SQL. Show per-product historical and forecast demand, error metrics, and target units. The offline HTML dashboard from the local project remains available.
8. Shut down compute, remove unnecessary triggers, and clean up project resources when finished. Do not delete shared resources. Check Cost Management.

## Account costs

Microsoft's free account for eligible new customers offers USD 200 credit for up to 30 days and selected services within stated limits. Some cloud resources cost money. Continuing usage beyond the free offer requires upgrading to pay-as-you-go. The student credit requires current eligibility, so a graduate should not assume eligibility.

- [Azure account offer](https://azure.microsoft.com/en-in/pricing/purchase-options/azure-account/)
- [Azure pricing calculator](https://azure.microsoft.com/en-in/pricing/calculator/)
- [Microsoft sample Databricks and Delta Lake ETL architecture](https://learn.microsoft.com/en-us/azure/architecture/solution-ideas/articles/ingest-etl-stream-with-adb)
- [Data Factory copy activity](https://learn.microsoft.com/en-us/azure/data-factory/copy-activity-overview)

Azure code needs your own configured workspace, storage paths, permissions and compute. No credentials or Azure resource deployment is included.
