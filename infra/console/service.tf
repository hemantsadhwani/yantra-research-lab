# The state: hidden markets, looks, the one opening per market, the day's spend, and the studies each
# team keeps (every such row starts with the team's own key). Every rule is
# one conditional write, so the table decides, not the server that asked first.
resource "aws_dynamodb_table" "state" {
  name         = "${local.name}-state"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "key"
  range_key    = "sort"
  attribute {
    name = "key"
    type = "S"
  }
  attribute {
    name = "sort"
    type = "S"
  }
  ttl {
    attribute_name = "expires"
    enabled        = true
  }
}

resource "aws_cloudwatch_log_group" "api" {
  name              = "/aws/lambda/${local.name}-api"
  retention_in_days = 14
}

resource "aws_iam_role" "api" {
  name = "${local.name}-api"
  assume_role_policy = jsonencode({
    Version   = "2012-10-17"
    Statement = [{ Effect = "Allow", Action = "sts:AssumeRole", Principal = { Service = "lambda.amazonaws.com" } }]
  })
}

# Two models, one table, its own log. Nothing else.
resource "aws_iam_role_policy" "api" {
  name = "api"
  role = aws_iam_role.api.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid      = "TwoModels", Effect = "Allow", Action = "bedrock:InvokeModel"
        Resource = [for model in var.models : "arn:aws:bedrock:${var.region}::foundation-model/${model}"]
      },
      {
        Sid      = "OneTable", Effect = "Allow"
        Action   = ["dynamodb:GetItem", "dynamodb:PutItem", "dynamodb:UpdateItem", "dynamodb:Query"]
        Resource = aws_dynamodb_table.state.arn
      },
      {
        Sid      = "OwnLog", Effect = "Allow", Action = ["logs:CreateLogStream", "logs:PutLogEvents"]
        Resource = "${aws_cloudwatch_log_group.api.arn}:*"
      },
    ]
  })
}

resource "aws_lambda_function" "api" {
  function_name                  = "${local.name}-api"
  role                           = aws_iam_role.api.arn
  runtime                        = "python3.13"
  architectures                  = ["arm64"]
  handler                        = "run.sh" # the adapter starts this script, which starts uvicorn
  layers                         = [var.adapter_layer]
  filename                       = "${path.module}/build/api.zip"
  source_code_hash               = filebase64sha256("${path.module}/build/api.zip")
  memory_size                    = 1769 # one whole CPU: the backtests are plain Python
  timeout                        = 180
  reserved_concurrent_executions = 20 # a ceiling, not kept warm: six studies at once leave room for the pages
  environment {
    variables = merge(local.sign_in, {
      AWS_LAMBDA_EXEC_WRAPPER      = "/opt/bootstrap"
      AWS_LWA_INVOKE_MODE          = "response_stream"
      AWS_LWA_PORT                 = "8080"
      AWS_LWA_READINESS_CHECK_PATH = "/healthz"
      MODELS                       = "bedrock"
      YANTRA_ENV                   = var.environment
      STATE_TABLE                  = aws_dynamodb_table.state.name
      DAILY_USD                    = tostring(var.daily_usd)
      ORIGIN_SECRET                = random_password.origin.result
    })
  }
  depends_on = [aws_iam_role_policy.api]
}

# API Gateway would hold the reply until it is whole. A function URL sends each step as it happens.
resource "aws_lambda_function_url" "api" {
  function_name      = aws_lambda_function.api.function_name
  authorization_type = "NONE" # public on purpose: the service refuses a call without CloudFront's secret
  invoke_mode        = "RESPONSE_STREAM"
}

resource "aws_lambda_permission" "url" {
  statement_id           = "FunctionURLAllowPublicAccess"
  action                 = "lambda:InvokeFunctionUrl"
  function_name          = aws_lambda_function.api.function_name
  principal              = "*"
  function_url_auth_type = "NONE"
}

# Needed since October 2025. The condition keeps it to calls through the URL.
resource "aws_lambda_permission" "url_invoke" {
  statement_id             = "FunctionURLInvokeAllowPublicAccess"
  action                   = "lambda:InvokeFunction"
  function_name            = aws_lambda_function.api.function_name
  principal                = "*"
  invoked_via_function_url = true
}
