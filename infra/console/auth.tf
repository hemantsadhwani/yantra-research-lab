# Sign-in (ADR-0022): Cognito's own sign-in page, one app without a secret, and one group for each team.
#
#   page -(code + PKCE)-> Cognito -(access token, 60 minutes)-> page -(Authorization)-> CloudFront -> service
#
# The service checks each token itself. The pool stays when sign_in is false, so nobody loses an account.
locals {
  # Sign-in returns to this address. It is written here, not read from the distribution: the service needs
  # the app's id, the app needs the address, and the address needs the service. Terraform refuses that circle.
  console_address = { dev = "https://d2f2ga8c2lf0be.cloudfront.net", prod = "" }[var.environment]
  has_pool        = local.console_address == "" ? 0 : 1
  sign_in_page    = one([for name in random_string.sign_in[*].result : "https://${local.name}-${name}.auth.${var.region}.amazoncognito.com"])
  sign_in = var.sign_in && local.has_pool == 1 ? {
    SIGN_IN_ISSUER = "https://${aws_cognito_user_pool.people[0].endpoint}"
    SIGN_IN_CLIENT = aws_cognito_user_pool_client.console[0].id
    SIGN_IN_PAGE   = local.sign_in_page
  } : {}
}

resource "aws_cognito_user_pool" "people" {
  count                    = local.has_pool
  name                     = "${local.name}-people"
  user_pool_tier           = "LITE" # free up to 10,000 active users a month
  deletion_protection      = "ACTIVE"
  auto_verified_attributes = ["email"]
  mfa_configuration        = "OPTIONAL"
  software_token_mfa_configuration { enabled = true }
  username_configuration { case_sensitive = false }
  admin_create_user_config { allow_admin_create_user_only = true } # nobody can sign up alone

  password_policy {
    minimum_length                   = 12
    require_lowercase                = true
    require_uppercase                = true
    require_numbers                  = true
    require_symbols                  = true
    temporary_password_validity_days = 3
  }

  account_recovery_setting {
    recovery_mechanism {
      name     = "verified_email"
      priority = 1
    }
  }
}

resource "aws_cognito_user_pool_client" "console" {
  count                                = local.has_pool
  name                                 = "${local.name}-console"
  user_pool_id                         = aws_cognito_user_pool.people[0].id
  generate_secret                      = false # a browser cannot keep one; the page uses PKCE
  allowed_oauth_flows_user_pool_client = true
  allowed_oauth_flows                  = ["code"]
  allowed_oauth_scopes                 = ["openid"]
  supported_identity_providers         = ["COGNITO"]
  callback_urls                        = ["${local.console_address}/"]
  logout_urls                          = ["${local.console_address}/"]
  explicit_auth_flows                  = ["ALLOW_REFRESH_TOKEN_AUTH"] # a password works only on Cognito's own page
  prevent_user_existence_errors        = "ENABLED"
  enable_token_revocation              = true
  access_token_validity                = 60
  id_token_validity                    = 60
  refresh_token_validity               = 1
  token_validity_units {
    access_token  = "minutes"
    id_token      = "minutes"
    refresh_token = "hours"
  }
}

resource "random_string" "sign_in" {
  count   = local.has_pool
  length  = 6
  upper   = false
  special = false
}

resource "aws_cognito_user_pool_domain" "sign_in" {
  count        = local.has_pool
  domain       = "${local.name}-${random_string.sign_in[0].result}"
  user_pool_id = aws_cognito_user_pool.people[0].id
}

# A person in the group team-<name> works in that team's private space, and in no other.
resource "aws_cognito_user_group" "team" {
  for_each     = local.has_pool == 1 ? var.teams : []
  name         = "team-${each.value}"
  user_pool_id = aws_cognito_user_pool.people[0].id
  description  = "Shares one private space of kept studies."
}

check "sign_in_returns_to_this_console" {
  assert {
    condition     = local.has_pool == 0 || local.console_address == "https://${one(aws_cloudfront_distribution.site[*].domain_name)}"
    error_message = "console_address in auth.tf is not this console's address, so sign-in would not come back."
  }
}
