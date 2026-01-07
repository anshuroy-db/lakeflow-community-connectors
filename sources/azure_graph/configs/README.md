# Azure Graph API Connector Configuration

This directory contains configuration files for the Azure Graph API connector.

## Configuration File: dev_config.json

Required parameters:
- `tenant_id`: Your Azure AD tenant ID (from Azure Portal > Azure Active Directory > Tenant information)
- `client_id`: Application (client) ID of the registered application
- `client_secret`: Client secret value for the registered application

### Setup Instructions

1. **Register an Application in Azure AD:**
   - Go to Azure Portal > Azure Active Directory > App registrations
   - Click "New registration"
   - Provide a name (e.g., "LakeflowGraphConnector")
   - Click "Register"

2. **Get Your Credentials:**
   - Copy the "Application (client) ID" to `client_id`
   - Copy the "Directory (tenant) ID" to `tenant_id`
   - Go to "Certificates & secrets" > "Client secrets" > "New client secret"
   - Copy the secret value to `client_secret` (store securely!)

3. **Grant API Permissions:**
   - Go to "API permissions" > "Add a permission"
   - Select "Microsoft Graph"
   - Choose "Application permissions"
   - Add required permissions:
     - `User.Read.All` - Read all users
     - `Group.Read.All` - Read all groups
     - `Organization.Read.All` - Read organization information
     - `Device.Read.All` - Read all devices
     - `Application.Read.All` - Read all applications
     - `Directory.Read.All` - Read directory data
   - Click "Grant admin consent for [Tenant]"

4. **Configure dev_config.json:**
   ```json
   {
     "tenant_id": "xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx",
     "client_id": "xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx",
     "client_secret": "your-secret-value-here"
   }
   ```

## Security Notes

- Never commit real credentials to version control
- Use Azure Key Vault in production
- Rotate secrets regularly
- Apply principle of least privilege to API permissions
