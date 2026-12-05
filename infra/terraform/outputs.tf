output "app_url" {
  value = "https://${azurerm_container_app.app.ingress[0].fqdn}"
}

output "resource_group" {
  value = azurerm_resource_group.main.name
}

output "container_app_name" {
  value = azurerm_container_app.app.name
}

output "model_storage_account" {
  value = azurerm_storage_account.models.name
}

# Values for the GitHub repo variables used by the Deploy workflow
output "github_variables" {
  value = {
    AZURE_CLIENT_ID       = azurerm_user_assigned_identity.github.client_id
    AZURE_TENANT_ID       = azurerm_user_assigned_identity.github.tenant_id
    AZURE_SUBSCRIPTION_ID = var.subscription_id
    RESOURCE_GROUP        = azurerm_resource_group.main.name
    CONTAINER_APP_NAME    = azurerm_container_app.app.name
  }
}
