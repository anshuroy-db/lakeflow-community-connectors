import requests
from typing import Dict, List, Iterator, Optional, Any
from pyspark.sql.types import *
from datetime import datetime
import json
import time


class LakeflowConnect:
    """
    LakeflowConnect implementation for Microsoft Azure Graph API.
    Provides access to Microsoft 365 organizational data including Users, Groups, Messages, Events, and more.
    """

    def __init__(self, options: dict[str, str]) -> None:
        """
        Initialize the Azure Graph API connector.
        
        Args:
            options: Dictionary containing:
                - tenant_id: Azure AD tenant ID
                - client_id: Application (client) ID
                - client_secret: Client secret for authentication
        """
        self.tenant_id = options.get("tenant_id")
        self.client_id = options.get("client_id")
        self.client_secret = options.get("client_secret")
        self.base_url = "https://graph.microsoft.com/v1.0"
        self.auth_url = f"https://login.microsoftonline.com/{self.tenant_id}/oauth2/v2.0/token"
        
        # Validate required parameters
        if not all([self.tenant_id, self.client_id, self.client_secret]):
            raise ValueError("tenant_id, client_id, and client_secret are required")
        
        # Token management
        self._access_token = None
        self._token_expiry = None
        
        # Rate limit tracking
        self._rate_limit_remaining = None
        self._rate_limit_reset = None

    def _get_access_token(self) -> str:
        """
        Obtain or refresh OAuth 2.0 access token using Service Principal flow.
        Implements token caching to minimize API calls.
        
        Returns:
            Bearer token string for Graph API authentication
        """
        # Return cached token if still valid
        if self._access_token and self._token_expiry:
            if datetime.now().timestamp() < self._token_expiry - 60:  # 60s buffer
                return self._access_token
        
        # Request new token
        token_data = {
            "client_id": self.client_id,
            "client_secret": self.client_secret,
            "scope": "https://graph.microsoft.com/.default",
            "grant_type": "client_credentials"
        }
        
        headers = {"Content-Type": "application/x-www-form-urlencoded"}
        
        response = requests.post(self.auth_url, data=token_data, headers=headers)
        response.raise_for_status()
        
        token_response = response.json()
        self._access_token = token_response["access_token"]
        self._token_expiry = datetime.now().timestamp() + token_response["expires_in"]
        
        return self._access_token

    def _make_request(self, endpoint: str, params: Optional[Dict] = None) -> Dict:
        """
        Make an authenticated request to the Microsoft Graph API with retry logic.
        Handles rate limiting (429 responses) with exponential backoff.
        
        Args:
            endpoint: API endpoint path (without base URL)
            params: Query parameters
            
        Returns:
            JSON response as dictionary
        """
        url = f"{self.base_url}/{endpoint}"
        headers = {
            "Authorization": f"Bearer {self._get_access_token()}",
            "Content-Type": "application/json"
        }
        
        max_retries = 3
        retry_delay = 1
        
        for attempt in range(max_retries):
            try:
                response = requests.get(url, headers=headers, params=params, timeout=30)
                
                # Handle rate limiting
                if response.status_code == 429:
                    retry_after = int(response.headers.get("Retry-After", retry_delay))
                    if attempt < max_retries - 1:
                        time.sleep(retry_after)
                        continue
                
                response.raise_for_status()
                
                # Track rate limit info
                self._rate_limit_remaining = response.headers.get("X-RateLimit-Remaining")
                self._rate_limit_reset = response.headers.get("X-RateLimit-Reset")
                
                return response.json()
            
            except requests.exceptions.RequestException as e:
                if attempt == max_retries - 1:
                    raise
                time.sleep(retry_delay)
                retry_delay *= 2
        
        raise Exception("Failed to complete request after retries")

    def list_tables(self) -> list[str]:
        """
        List all supported tables for data ingestion.
        
        Returns:
            List of table names available from Azure Graph API
        """
        return [
            "users",
            "groups",
            "organization",
            "directory_roles",
            "devices",
            "applications",
            "service_principals",
        ]

    def get_table_schema(self, table_name: str, table_options: dict[str, str]) -> StructType:
        """
        Get the Spark schema for a specific table.
        Uses explicit StructType definitions (not MapType) for nested objects.
        
        Args:
            table_name: Name of the table
            table_options: Optional parameters for schema retrieval
            
        Returns:
            StructType representing the table schema
        """
        if table_name not in self.list_tables():
            raise ValueError(f"Unsupported table: {table_name}. Supported tables: {self.list_tables()}")

        schemas = {
            "users": StructType([
                StructField("id", StringType(), False),
                StructField("userPrincipalName", StringType(), True),
                StructField("displayName", StringType(), True),
                StructField("mail", StringType(), True),
                StructField("mailNickname", StringType(), True),
                StructField("givenName", StringType(), True),
                StructField("surname", StringType(), True),
                StructField("jobTitle", StringType(), True),
                StructField("department", StringType(), True),
                StructField("officeLocation", StringType(), True),
                StructField("mobilePhone", StringType(), True),
                StructField("businessPhones", ArrayType(StringType()), True),
                StructField("city", StringType(), True),
                StructField("country", StringType(), True),
                StructField("state", StringType(), True),
                StructField("postalCode", StringType(), True),
                StructField("streetAddress", StringType(), True),
                StructField("employeeId", StringType(), True),
                StructField("accountEnabled", BooleanType(), True),
                StructField("userType", StringType(), True),
                StructField("createdDateTime", StringType(), True),
                StructField("lastPasswordChangeDateTime", StringType(), True),
                StructField("imAddresses", ArrayType(StringType()), True),
                StructField("categories", ArrayType(StringType()), True),
                StructField("preferredLanguage", StringType(), True),
            ]),
            
            "groups": StructType([
                StructField("id", StringType(), False),
                StructField("displayName", StringType(), True),
                StructField("description", StringType(), True),
                StructField("mail", StringType(), True),
                StructField("mailEnabled", BooleanType(), True),
                StructField("mailNickname", StringType(), True),
                StructField("securityEnabled", BooleanType(), True),
                StructField("visibility", StringType(), True),
                StructField("createdDateTime", StringType(), True),
                StructField("groupTypes", ArrayType(StringType()), True),
                StructField("createdByAppId", StringType(), True),
                StructField("onPremisesSyncEnabled", BooleanType(), True),
                StructField("membershipRuleProcessingState", StringType(), True),
                StructField("membershipRule", StringType(), True),
                StructField("proxyAddresses", ArrayType(StringType()), True),
                StructField("classification", StringType(), True),
            ]),
            
            "organization": StructType([
                StructField("id", StringType(), False),
                StructField("displayName", StringType(), True),
                StructField("technicalNotificationMails", ArrayType(StringType()), True),
                StructField("createdDateTime", StringType(), True),
                StructField("assignedPlans", ArrayType(StructType([
                    StructField("assignedDateTime", StringType(), True),
                    StructField("capabilityStatus", StringType(), True),
                    StructField("service", StringType(), True),
                    StructField("servicePlanId", StringType(), True),
                ])), True),
                StructField("businessPhones", ArrayType(StringType()), True),
                StructField("city", StringType(), True),
                StructField("country", StringType(), True),
                StructField("countryLetterCode", StringType(), True),
                StructField("state", StringType(), True),
                StructField("postalCode", StringType(), True),
                StructField("streetAddress", StringType(), True),
                StructField("verifiedDomains", ArrayType(StructType([
                    StructField("capabilities", ArrayType(StringType()), True),
                    StructField("isDefault", BooleanType(), True),
                    StructField("isInitial", BooleanType(), True),
                    StructField("name", StringType(), True),
                    StructField("type", StringType(), True),
                ])), True),
                StructField("privacyProfile", StructType([
                    StructField("contactITName", StringType(), True),
                    StructField("contactITEmailAddress", StringType(), True),
                    StructField("contactITPhones", ArrayType(StringType()), True),
                    StructField("statementUrl", StringType(), True),
                ]), True),
                StructField("defaultUsageLocation", StringType(), True),
                StructField("preferredLanguage", StringType(), True),
            ]),
            
            "directory_roles": StructType([
                StructField("id", StringType(), False),
                StructField("displayName", StringType(), True),
                StructField("description", StringType(), True),
                StructField("roleTemplateId", StringType(), True),
            ]),
            
            "devices": StructType([
                StructField("id", StringType(), False),
                StructField("displayName", StringType(), True),
                StructField("accountEnabled", BooleanType(), True),
                StructField("createdDateTime", StringType(), True),
                StructField("deviceId", StringType(), True),
                StructField("isCompliant", BooleanType(), True),
                StructField("isManaged", BooleanType(), True),
                StructField("operatingSystem", StringType(), True),
                StructField("operatingSystemVersion", StringType(), True),
                StructField("physicalIds", ArrayType(StringType()), True),
                StructField("trustType", StringType(), True),
                StructField("kind", StringType(), True),
                StructField("deviceType", StringType(), True),
                StructField("deviceCategory", StringType(), True),
                StructField("deviceOwnership", StringType(), True),
                StructField("enrollmentProfileName", StringType(), True),
                StructField("enrollmentType", StringType(), True),
                StructField("systemLabels", ArrayType(StringType()), True),
                StructField("approximateLastSignInDateTime", StringType(), True),
                StructField("lastSignInDateTime", StringType(), True),
            ]),
            
            "applications": StructType([
                StructField("id", StringType(), False),
                StructField("appId", StringType(), True),
                StructField("displayName", StringType(), True),
                StructField("description", StringType(), True),
                StructField("createdDateTime", StringType(), True),
                StructField("disabledByMicrosoftStatus", StringType(), True),
                StructField("groupMembershipClaims", StringType(), True),
                StructField("identifierUris", ArrayType(StringType()), True),
                StructField("info", StructType([
                    StructField("logoUrl", StringType(), True),
                    StructField("marketingUrl", StringType(), True),
                    StructField("privacyStatementUrl", StringType(), True),
                    StructField("supportUrl", StringType(), True),
                    StructField("termsOfServiceUrl", StringType(), True),
                ]), True),
                StructField("isDeviceOnlyAuthSupported", BooleanType(), True),
                StructField("isFallbackPublicClient", BooleanType(), True),
                StructField("keyCredentials", ArrayType(StructType([
                    StructField("customKeyIdentifier", StringType(), True),
                    StructField("displayName", StringType(), True),
                    StructField("endDateTime", StringType(), True),
                    StructField("key", StringType(), True),
                    StructField("keyId", StringType(), True),
                    StructField("startDateTime", StringType(), True),
                    StructField("type", StringType(), True),
                    StructField("usage", StringType(), True),
                ])), True),
                StructField("publisherDomain", StringType(), True),
                StructField("requiredResourceAccess", ArrayType(StructType([
                    StructField("resourceAppId", StringType(), True),
                    StructField("resourceAccess", ArrayType(StructType([
                        StructField("id", StringType(), True),
                        StructField("type", StringType(), True),
                    ])), True),
                ])), True),
                StructField("signInAudience", StringType(), True),
                StructField("tags", ArrayType(StringType()), True),
                StructField("tokenEncryptionKeyId", StringType(), True),
                StructField("defaultRedirectUri", StringType(), True),
                StructField("certification", StringType(), True),
            ]),
            
            "service_principals": StructType([
                StructField("id", StringType(), False),
                StructField("appId", StringType(), True),
                StructField("displayName", StringType(), True),
                StructField("description", StringType(), True),
                StructField("createdDateTime", StringType(), True),
                StructField("accountEnabled", BooleanType(), True),
                StructField("appOwnerOrganizationId", StringType(), True),
                StructField("appRoleAssignmentRequired", BooleanType(), True),
                StructField("appRoles", ArrayType(StructType([
                    StructField("allowedMemberTypes", ArrayType(StringType()), True),
                    StructField("description", StringType(), True),
                    StructField("displayName", StringType(), True),
                    StructField("id", StringType(), True),
                    StructField("isEnabled", BooleanType(), True),
                    StructField("origin", StringType(), True),
                    StructField("value", StringType(), True),
                ])), True),
                StructField("applicationTemplateId", StringType(), True),
                StructField("homepage", StringType(), True),
                StructField("info", StructType([
                    StructField("logoUrl", StringType(), True),
                    StructField("marketingUrl", StringType(), True),
                    StructField("privacyStatementUrl", StringType(), True),
                    StructField("supportUrl", StringType(), True),
                    StructField("termsOfServiceUrl", StringType(), True),
                ]), True),
                StructField("keyCredentials", ArrayType(StructType([
                    StructField("customKeyIdentifier", StringType(), True),
                    StructField("displayName", StringType(), True),
                    StructField("endDateTime", StringType(), True),
                    StructField("key", StringType(), True),
                    StructField("keyId", StringType(), True),
                    StructField("startDateTime", StringType(), True),
                    StructField("type", StringType(), True),
                    StructField("usage", StringType(), True),
                ])), True),
                StructField("oauth2PermissionScopes", ArrayType(StructType([
                    StructField("adminConsentDescription", StringType(), True),
                    StructField("adminConsentDisplayName", StringType(), True),
                    StructField("id", StringType(), True),
                    StructField("isEnabled", BooleanType(), True),
                    StructField("origin", StringType(), True),
                    StructField("type", StringType(), True),
                    StructField("userConsentDescription", StringType(), True),
                    StructField("userConsentDisplayName", StringType(), True),
                    StructField("value", StringType(), True),
                ])), True),
                StructField("passwordCredentials", ArrayType(StructType([
                    StructField("customKeyIdentifier", StringType(), True),
                    StructField("displayName", StringType(), True),
                    StructField("endDateTime", StringType(), True),
                    StructField("hint", StringType(), True),
                    StructField("keyId", StringType(), True),
                    StructField("secretText", StringType(), True),
                    StructField("startDateTime", StringType(), True),
                ])), True),
                StructField("publisherName", StringType(), True),
                StructField("replyUrls", ArrayType(StringType()), True),
                StructField("servicePrincipalNames", ArrayType(StringType()), True),
                StructField("servicePrincipalType", StringType(), True),
                StructField("tags", ArrayType(StringType()), True),
            ]),
        }
        
        return schemas[table_name]

    def read_table_metadata(self, table_name: str, table_options: dict[str, str]) -> dict:
        """
        Get table metadata including primary keys, cursor field, and ingestion type.
        
        Args:
            table_name: Name of the table
            table_options: Optional parameters for metadata retrieval
            
        Returns:
            Dictionary containing:
                - primary_keys: List of primary key column names
                - cursor_field: Field to use for incremental reads (if applicable)
                - ingestion_type: "snapshot", "append", or "cdc"
        """
        if table_name not in self.list_tables():
            raise ValueError(f"Unsupported table: {table_name}. Supported tables: {self.list_tables()}")

        metadata = {
            "users": {
                "primary_keys": ["id"],
                "ingestion_type": "snapshot",
            },
            "groups": {
                "primary_keys": ["id"],
                "ingestion_type": "snapshot",
            },
            "organization": {
                "primary_keys": ["id"],
                "ingestion_type": "snapshot",
            },
            "directory_roles": {
                "primary_keys": ["id"],
                "ingestion_type": "snapshot",
            },
            "devices": {
                "primary_keys": ["id"],
                "ingestion_type": "snapshot",
            },
            "applications": {
                "primary_keys": ["id"],
                "ingestion_type": "snapshot",
            },
            "service_principals": {
                "primary_keys": ["id"],
                "ingestion_type": "snapshot",
            },
        }
        
        return metadata[table_name]

    def read_table(
        self, table_name: str, start_offset: dict, table_options: dict[str, str]
    ) -> (Iterator[dict], dict):
        """
        Read records from a table.
        Implements pagination using @odata.nextLink from Graph API responses.
        
        Args:
            table_name: Name of the table to read
            start_offset: Pagination offset from previous read (or None for first batch)
            table_options: Optional parameters for reading the table
            
        Returns:
            Tuple of (Iterator of record dictionaries, next_offset dictionary)
        """
        if table_name not in self.list_tables():
            raise ValueError(f"Unsupported table: {table_name}. Supported tables: {self.list_tables()}")

        # Determine starting point for pagination
        start_url = None
        if start_offset and "next_link" in start_offset:
            start_url = start_offset["next_link"]

        # Get records and next link
        records, next_link = self._fetch_records(table_name, start_url)

        # Create iterator from records
        def record_iterator():
            for record in records:
                yield record

        # Prepare next offset
        next_offset = {"next_link": next_link} if next_link else None

        return record_iterator(), next_offset

    def _fetch_records(self, table_name: str, start_url: Optional[str] = None) -> (List[Dict], Optional[str]):
        """
        Fetch records from the Graph API endpoint for a specific table.
        
        Args:
            table_name: Name of the table
            start_url: Optional continuation URL from previous request
            
        Returns:
            Tuple of (list of records, next link for pagination)
        """
        # Build endpoint mapping
        endpoints = {
            "users": "users",
            "groups": "groups",
            "organization": "organization",
            "directory_roles": "directoryRoles",
            "devices": "devices",
            "applications": "applications",
            "service_principals": "servicePrincipals",
        }

        # Build query parameters
        params = {
            "$top": 100,  # Fetch 100 records per request
        }

        # Add column selection to reduce payload
        select_fields = {
            "users": "id,userPrincipalName,displayName,mail,mailNickname,givenName,surname,jobTitle,department,officeLocation,mobilePhone,businessPhones,city,country,state,postalCode,streetAddress,employeeId,accountEnabled,userType,createdDateTime,lastPasswordChangeDateTime,imAddresses,categories,preferredLanguage",
            "groups": "id,displayName,description,mail,mailEnabled,mailNickname,securityEnabled,visibility,createdDateTime,groupTypes,createdByAppId,onPremisesSyncEnabled,membershipRuleProcessingState,membershipRule,proxyAddresses,classification",
            "organization": "id,displayName,technicalNotificationMails,createdDateTime,assignedPlans,businessPhones,city,country,countryLetterCode,state,postalCode,streetAddress,verifiedDomains,privacyProfile,defaultUsageLocation,preferredLanguage",
            "directory_roles": "id,displayName,description,roleTemplateId",
            "devices": "id,displayName,accountEnabled,createdDateTime,deviceId,isCompliant,isManaged,operatingSystem,operatingSystemVersion,physicalIds,trustType,kind,deviceType,deviceCategory,deviceOwnership,enrollmentProfileName,enrollmentType,systemLabels,approximateLastSignInDateTime,lastSignInDateTime",
            "applications": "id,appId,displayName,description,createdDateTime,disabledByMicrosoftStatus,groupMembershipClaims,identifierUris,info,isDeviceOnlyAuthSupported,isFallbackPublicClient,keyCredentials,publisherDomain,requiredResourceAccess,signInAudience,tags,tokenEncryptionKeyId,defaultRedirectUri,certification",
            "service_principals": "id,appId,displayName,description,createdDateTime,accountEnabled,appOwnerOrganizationId,appRoleAssignmentRequired,appRoles,applicationTemplateId,homepage,info,keyCredentials,oauth2PermissionScopes,passwordCredentials,publisherName,replyUrls,servicePrincipalNames,servicePrincipalType,tags",
        }
        
        if table_name in select_fields:
            params["$select"] = select_fields[table_name]

        # Use provided URL or build from endpoint
        if start_url:
            # Extract parameters from start_url if needed
            response_data = self._make_request_from_url(start_url)
        else:
            endpoint = endpoints[table_name]
            response_data = self._make_request(endpoint, params=params)

        # Extract records
        records = response_data.get("value", [])

        # Get next link for pagination
        next_link = response_data.get("@odata.nextLink")

        return records, next_link

    def _make_request_from_url(self, full_url: str) -> Dict:
        """
        Make a request using a full URL (e.g., from @odata.nextLink).
        
        Args:
            full_url: Complete URL for the request
            
        Returns:
            JSON response as dictionary
        """
        headers = {
            "Authorization": f"Bearer {self._get_access_token()}",
            "Content-Type": "application/json"
        }
        
        max_retries = 3
        retry_delay = 1
        
        for attempt in range(max_retries):
            try:
                response = requests.get(full_url, headers=headers, timeout=30)
                
                # Handle rate limiting
                if response.status_code == 429:
                    retry_after = int(response.headers.get("Retry-After", retry_delay))
                    if attempt < max_retries - 1:
                        time.sleep(retry_after)
                        continue
                
                response.raise_for_status()
                
                # Track rate limit info
                self._rate_limit_remaining = response.headers.get("X-RateLimit-Remaining")
                self._rate_limit_reset = response.headers.get("X-RateLimit-Reset")
                
                return response.json()
            
            except requests.exceptions.RequestException as e:
                if attempt == max_retries - 1:
                    raise
                time.sleep(retry_delay)
                retry_delay *= 2
        
        raise Exception("Failed to complete request after retries")
