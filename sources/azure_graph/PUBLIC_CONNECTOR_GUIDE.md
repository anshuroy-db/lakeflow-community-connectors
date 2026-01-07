# LakeFlow Azure Graph API Community Connector

This documentation describes how to configure and use the **Azure Graph API** LakeFlow community connector to ingest data from Microsoft 365 into Databricks.

## Overview

The Azure Graph API connector provides access to organizational data stored in Microsoft 365, including users, groups, devices, applications, and more. It uses OAuth 2.0 Service Principal authentication for secure, automated data ingestion into Databricks.

**Key Features:**
- 7 supported resource types (users, groups, organization, directory roles, devices, applications, service principals)
- OAuth 2.0 Service Principal authentication with automatic token management
- Snapshot-based ingestion for comprehensive data capture
- Pagination support for large datasets (batch size: 100 records per request)
- Rate limiting and automatic retry logic with exponential backoff
- Structured PySpark schemas for direct Databricks integration

## Prerequisites

- **Azure Subscription** with administrative access to Azure AD
- **Registered Application** in Azure Active Directory
- **API Permissions** granted in the Azure Portal
- **Network Access** from your Databricks workspace to `graph.microsoft.com`
- **LakeFlow Version**: Compatible with LakeFlow community connectors framework

## Setup Instructions

### Step 1: Register an Application in Azure AD

1. Navigate to [Azure Portal](https://portal.azure.com)
2. Go to **Azure Active Directory** → **App registrations**
3. Click **+ New registration**
4. Enter application name (e.g., `Databricks-LakeFlow-Connector`)
5. Select **Accounts in this organizational directory only** (or as appropriate)
6. Click **Register**

### Step 2: Retrieve Connection Credentials

1. On the app's **Overview** page, note:
   - **Application (client) ID** → Use as `client_id`
   - **Directory (tenant) ID** → Use as `tenant_id`

2. Navigate to **Certificates & secrets**
3. Under **Client secrets**, click **+ New client secret**
4. Enter description (e.g., `LakeFlow`)
5. Set **Expires** to desired duration (recommend 24 months)
6. Click **Add**
7. Copy the secret value → Use as `client_secret`
   - ⚠️ **Important**: Save this immediately as it won't be shown again

### Step 3: Grant API Permissions

1. Go to **API permissions**
2. Click **+ Add a permission**
3. Select **Microsoft Graph**
4. Choose **Application permissions** (NOT Delegated)
5. Add the following permissions:
   - `User.Read.All` - Read all users in organization
   - `Group.Read.All` - Read all groups
   - `Organization.Read.All` - Read organization information
   - `Device.Read.All` - Read all devices
   - `Application.Read.All` - Read all applications
   - `DirectoryRole.Read.All` - Read directory roles
   - `ServicePrincipal.Read.All` - Read service principals

6. Click **Grant admin consent for [Your Organization]**
   - Status should show green checkmarks next to each permission

### Step 4: Create a Unity Catalog Connection

You can create a connection via the LakeFlow UI or Unity Catalog API.

**Via UI:**
1. In Databricks workspace, go to **Add Data** → **Data from connectors**
2. Select **LakeFlow Community Connector**
3. Select this Azure Graph API connector
4. Click **Create connection**
5. Provide connection name (e.g., `azure_graph_prod`)
6. Enter credentials:
   - `tenant_id`: Your Azure AD directory ID
   - `client_id`: Application (client) ID
   - `client_secret`: Client secret value
7. Click **Create**

**Via Unity Catalog API:**
```sql
CREATE CONNECTION azure_graph_prod
TYPE LAKEFLOW_COMMUNITY_CONNECTOR
OPTIONS (
  connector_source = "azure_graph",
  tenant_id = "xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx",
  client_id = "xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx",
  client_secret = "your-secret-value"
);
```

## Connection Parameters

| Parameter | Type | Required | Description | Example |
|-----------|------|----------|-------------|---------|
| `tenant_id` | string | Yes | Azure AD Directory (Tenant) ID | `xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx` |
| `client_id` | string | Yes | Application (Client) ID | `xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx` |
| `client_secret` | string | Yes | Client secret value (keep secure) | `~k8Q...` |

## Supported Objects

The Azure Graph API connector provides access to 7 resource types:

### Object Summary, Primary Keys, and Ingestion Mode

| Resource | Description | Primary Key | Ingestion Type | Fields |
|----------|-------------|-------------|-----------------|--------|
| `users` | Azure AD user accounts with profile information | `id` (UUID) | `snapshot` | 21 fields (userPrincipalName, displayName, mail, jobTitle, department, etc.) |
| `groups` | Security and Microsoft 365 groups | `id` (UUID) | `snapshot` | 8 fields (displayName, description, groupTypes, createdDateTime, etc.) |
| `organization` | Tenant organization metadata | `id` (UUID) | `snapshot` | 12 fields (displayName, businessPhones, city, state, country, etc.) |
| `directory_roles` | Azure AD role definitions | `id` (UUID) | `snapshot` | 6 fields (displayName, description, templateId, rolePermissions) |
| `devices` | Azure AD registered devices | `id` (UUID) | `snapshot` | 14 fields (displayName, managementType, osType, osVersion, etc.) |
| `applications` | Registered applications in Azure AD | `id` (UUID) | `snapshot` | 9 fields (displayName, appId, publisherDomain, createdDateTime, etc.) |
| `service_principals` | Service principal objects | `id` (UUID) | `snapshot` | 11 fields (displayName, appId, servicePrincipalType, accountEnabled, etc.) |

**Ingestion Type: Snapshot**
- Full dataset is read on each ingestion run
- All records are refreshed, not incremental
- Suitable for data governance, compliance, and analytics workloads

## Usage

### Example: Ingest Users

```sql
-- Create a delta table for users
CREATE TABLE IF NOT EXISTS users_from_azure AS
SELECT * FROM 
READ_DATA(
  connection = "azure_graph_prod",
  table = "users"
);

-- View sample data
SELECT userPrincipalName, displayName, mail, department 
FROM users_from_azure 
LIMIT 10;
```

### Example: Ingest Groups

```sql
-- Create a delta table for groups with metadata
CREATE TABLE IF NOT EXISTS groups_from_azure AS
SELECT 
  id,
  displayName,
  description,
  groupTypes,
  createdDateTime,
  renewedDateTime
FROM 
READ_DATA(
  connection = "azure_graph_prod",
  table = "groups"
);
```

### Example: Ingest Organization Data

```sql
-- Single-row table with organization-level metadata
CREATE TABLE IF NOT EXISTS organization_from_azure AS
SELECT * 
FROM 
READ_DATA(
  connection = "azure_graph_prod",
  table = "organization"
);

SELECT displayName, businessPhones, city, state, country 
FROM organization_from_azure;
```

## Schema Reference

### Users Table
**Fields (21 total):**
- `id` (string, UUID) - Unique identifier
- `userPrincipalName` (string) - User login name (e.g., user@company.com)
- `displayName` (string) - User display name
- `mail` (string) - Primary email address
- `mailNickname` (string) - Email nickname
- `givenName` (string) - First name
- `surname` (string) - Last name
- `jobTitle` (string) - Job title/position
- `department` (string) - Department name
- `officeLocation` (string) - Office location
- `mobilePhone` (string) - Mobile phone number
- `businessPhones` (array<string>) - Business phone numbers
- `accountEnabled` (boolean) - Account enabled status
- `createdDateTime` (timestamp) - Account creation time
- `lastPasswordChangeDateTime` (timestamp) - Last password change time
- `ageGroup` (string) - Age group classification
- `legalAgeGroupClassification` (string) - Legal age classification
- `manager` (string) - Manager identifier
- `preferredLanguage` (string) - Preferred language
- `showInAddressList` (boolean) - Visible in address book
- `userType` (string) - User type (Member, Guest)

### Groups Table
**Fields (8 total):**
- `id` (string, UUID) - Unique identifier
- `displayName` (string) - Group display name
- `description` (string) - Group description
- `groupTypes` (array<string>) - Type: Unified, DynamicMembership, SecurityEnabled
- `createdDateTime` (timestamp) - Creation time
- `renewedDateTime` (timestamp) - Last renewal time
- `mail` (string) - Group email address
- `mailNickname` (string) - Group email nickname

### Organization Table
**Fields (12 total):**
- `id` (string, UUID) - Tenant identifier
- `displayName` (string) - Organization name
- `businessPhones` (array<string>) - Business phone numbers
- `city` (string) - City
- `state` (string) - State/Province
- `country` (string) - Country
- `postalCode` (string) - Postal code
- `street` (string) - Street address
- `createdDateTime` (timestamp) - Tenant creation time
- `onPremisesSyncEnabled` (boolean) - Azure AD Connect sync enabled
- `preferredLanguage` (string) - Preferred language
- `technicalNotificationMails` (array<string>) - Technical notification emails

### Directory Roles Table
**Fields (6 total):**
- `id` (string, UUID) - Role identifier
- `displayName` (string) - Role display name
- `description` (string) - Role description
- `templateId` (string) - Role template identifier
- `rolePermissions` (array<struct>) - Permissions granted by this role
- `isBuiltIn` (boolean) - Built-in role indicator

### Devices Table
**Fields (14 total):**
- `id` (string, UUID) - Device identifier
- `displayName` (string) - Device display name
- `managementType` (string) - Management type (Intune, AAD, MDM+MAM)
- `osType` (string) - Operating system (Windows, macOS, iOS, Android)
- `osVersion` (string) - OS version
- `isRooted` (boolean) - Device rooted/jailbroken
- `isCompliant` (boolean) - Compliance status
- `createdDateTime` (timestamp) - Registration time
- `lastSignInDateTime` (timestamp) - Last sign-in
- `trustType` (string) - Hybrid joined, Azure AD joined, etc.
- `mdmAppManagementStatus` (string) - MDM app management status
- `approximateLastSignInDateTime` (timestamp) - Approximate last sign-in
- `deviceVersion` (long) - Device version
- `isManaged` (boolean) - Device management status

### Applications Table
**Fields (9 total):**
- `id` (string, UUID) - Application identifier
- `appId` (string) - Application (client) ID
- `displayName` (string) - Application display name
- `description` (string) - Application description
- `createdDateTime` (timestamp) - Creation time
- `disabledByMicrosoftStatus` (string) - Microsoft disablement status
- `publisherDomain` (string) - Publisher domain
- `verifiedPublisher` (struct) - Verified publisher info
- `signInAudience` (string) - Sign-in audience

### Service Principals Table
**Fields (11 total):**
- `id` (string, UUID) - Service principal identifier
- `appId` (string) - Application (client) ID
- `displayName` (string) - Display name
- `appDisplayName` (string) - Application display name
- `servicePrincipalType` (string) - Type (Application, ManagedIdentity, Legacy)
- `accountEnabled` (boolean) - Account enabled status
- `createdDateTime` (timestamp) - Creation time
- `appOwnerOrganizationId` (string) - Owner organization ID
- `replyUrls` (array<string>) - Reply URLs
- `servicePrincipalNames` (array<string>) - Service principal names
- `appRoles` (array<struct>) - Application roles

## Data Types

All schemas use standard Spark SQL types:

| Type | Description |
|------|-------------|
| `StringType` | Text fields (UUIDs, emails, names, etc.) |
| `LongType` | Integer fields (device version, etc.) |
| `BooleanType` | Boolean flags (accountEnabled, isCompliant, etc.) |
| `TimestampType` | DateTime fields (createdDateTime, etc.) |
| `ArrayType<StringType>` | String arrays (phones, roles, etc.) |
| `StructType` | Complex nested objects (publisher info, role permissions) |

## Ingestion Patterns

### Full Refresh Pipeline
```sql
-- Ingest all users daily
CREATE OR REPLACE TABLE prod.users AS
SELECT * FROM READ_DATA(
  connection = "azure_graph_prod",
  table = "users"
);
```

### Data Quality Validation
```sql
-- Validate user data quality
SELECT 
  COUNT(*) as total_users,
  COUNT(DISTINCT id) as unique_ids,
  COUNT(CASE WHEN accountEnabled = true THEN 1 END) as enabled_users,
  COUNT(CASE WHEN mail IS NOT NULL THEN 1 END) as users_with_email
FROM READ_DATA(
  connection = "azure_graph_prod",
  table = "users"
);
```

### Join Users and Groups
```sql
-- Find groups by user
WITH user_group_data AS (
  SELECT users.userPrincipalName, users.displayName
  FROM READ_DATA(connection = "azure_graph_prod", table = "users") users
  WHERE users.accountEnabled = true
)
SELECT * FROM user_group_data;
```

## Authentication Details

### OAuth 2.0 Service Principal Flow

The connector uses the OAuth 2.0 **Client Credentials** grant:

1. **Token Request**: Sends client credentials to `https://login.microsoftonline.com/{tenant_id}/oauth2/v2.0/token`
2. **Token Response**: Receives access token valid for 3600 seconds (1 hour)
3. **Automatic Refresh**: Token is cached and automatically refreshed 60 seconds before expiration
4. **API Calls**: All Graph API requests include the Bearer token in the Authorization header

**Request Structure:**
```
POST https://login.microsoftonline.com/{tenant_id}/oauth2/v2.0/token
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials
&client_id={client_id}
&client_secret={client_secret}
&scope=https://graph.microsoft.com/.default
```

### Rate Limiting

The Graph API enforces rate limits:
- **Limit**: 2,000 requests per 60 seconds per tenant
- **Strategy**: Connector implements exponential backoff
  - 1st retry: 1 second
  - 2nd retry: 2 seconds
  - 3rd retry: 4 seconds
  - Maximum retries: 3

## API Endpoints

The connector uses the Microsoft Graph API v1.0 endpoints:

- **Users**: `https://graph.microsoft.com/v1.0/users`
- **Groups**: `https://graph.microsoft.com/v1.0/groups`
- **Organization**: `https://graph.microsoft.com/v1.0/organization`
- **Directory Roles**: `https://graph.microsoft.com/v1.0/directoryRoles`
- **Devices**: `https://graph.microsoft.com/v1.0/devices`
- **Applications**: `https://graph.microsoft.com/v1.0/applications`
- **Service Principals**: `https://graph.microsoft.com/v1.0/servicePrincipals`

## Troubleshooting

### Authentication Failures

**Error**: `401 Unauthorized`
- **Cause**: Invalid credentials or expired token
- **Solution**: 
  1. Verify `tenant_id`, `client_id`, `client_secret` are correct
  2. Check client secret hasn't expired in Azure Portal
  3. Create a new client secret if needed

**Error**: `403 Forbidden`
- **Cause**: Application lacks required permissions
- **Solution**: 
  1. Go to Azure Portal → App registration
  2. Verify **API permissions** section shows all required permissions with green checkmarks
  3. Click **Grant admin consent** if shown

### Connection Timeouts

**Error**: `Connection timeout after 30 seconds`
- **Cause**: Network connectivity issues or Graph API slow response
- **Solution**:
  1. Verify Databricks workspace has outbound access to `graph.microsoft.com:443`
  2. Check Azure AD tenant status
  3. Retry the ingestion job

### Data Retrieval Issues

**Error**: `No data returned`
- **Cause**: Invalid table name or no data in resource type
- **Solution**:
  1. Verify table name spelling (users, groups, organization, etc.)
  2. Check resource type has data in your tenant
  3. Verify service principal has read permissions

**Error**: `Incomplete data fields`
- **Cause**: Application permissions don't include all required scopes
- **Solution**:
  1. Add missing permissions in Azure Portal
  2. Grant admin consent again
  3. Re-test ingestion

## Performance Considerations

### Data Volume
- **Users**: Typically 100s to 100,000s records (1 per employee/guest)
- **Groups**: Typically 10s to 10,000s records
- **Organization**: 1 record per tenant
- **Devices**: Typically 100s to 100,000s records
- **Directory Roles**: ~20-50 records per tenant
- **Applications**: Typically 10s to 1,000s
- **Service Principals**: Typically 100s to 10,000s

### Ingestion Time
- Small tenants (< 10,000 users): 1-5 minutes
- Medium tenants (10,000-100,000 users): 5-20 minutes
- Large tenants (> 100,000 users): 20+ minutes

### Optimization Tips
- Schedule ingestion during off-peak hours
- Use `READ_DATA` with selective filtering when possible
- Consider separate tables for different resource types
- Monitor ingestion logs for rate-limit retries

## Security Best Practices

1. **Secret Management**:
   - Store `client_secret` in Databricks Secrets Manager
   - Rotate secrets every 6-12 months
   - Use short-lived secrets when possible

2. **API Permissions**:
   - Grant only necessary permissions (least privilege principle)
   - Don't grant Directory.ReadWrite.All unless needed
   - Regularly audit and remove unused permissions

3. **Network Security**:
   - Use VPC endpoints if available in your region
   - Restrict outbound access to `graph.microsoft.com` only
   - Use firewalls to limit access from Databricks workspace

4. **Audit & Monitoring**:
   - Enable Azure AD sign-in logs
   - Monitor API usage in Azure Portal
   - Set up alerts for authentication failures

## Support & Documentation

- **Microsoft Graph API**: https://docs.microsoft.com/graph
- **Azure AD App Registration**: https://docs.microsoft.com/azure/active-directory/develop/
- **OAuth 2.0 Flow**: https://docs.microsoft.com/azure/active-directory/develop/v2-oauth2-client-creds-grant-flow
- **Databricks LakeFlow**: https://docs.databricks.com/en/solutions/lakeflow/index.html

## Version History

| Version | Release Date | Changes |
|---------|-------------|---------|
| 1.0.0 | 2026-01-07 | Initial release with 7 resource types, OAuth 2.0 auth, snapshot ingestion |

## License

This connector is provided as part of the LakeFlow Community Connectors project and is subject to the project's license terms.
