# Only dev has its own address. The public address belongs to infra/track_record, which sends /api/* to
# the prod service from this stack.
resource "aws_s3_bucket" "site" {
  count         = local.own_address
  bucket        = "${local.name}-console-${data.aws_caller_identity.this.account_id}"
  force_destroy = true # it holds only files that publish.sh can upload again
}

resource "aws_s3_bucket_public_access_block" "site" {
  count                   = local.own_address
  bucket                  = aws_s3_bucket.site[0].id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_policy" "site" {
  count  = local.own_address
  bucket = aws_s3_bucket.site[0].id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Sid       = "OnlyThisDistribution", Effect = "Allow", Action = "s3:GetObject"
      Principal = { Service = "cloudfront.amazonaws.com" }
      Resource  = "${aws_s3_bucket.site[0].arn}/*"
      Condition = { StringEquals = { "AWS:SourceArn" = aws_cloudfront_distribution.site[0].arn } }
    }]
  })
}

resource "aws_cloudfront_origin_access_control" "site" {
  count                             = local.own_address
  name                              = "${local.name}-console"
  origin_access_control_origin_type = "s3"
  signing_behavior                  = "always"
  signing_protocol                  = "sigv4"
}

# The pages are paths, not files: a path without a file extension is served index.html.
resource "aws_cloudfront_function" "pages" {
  count   = local.own_address
  name    = "${local.name}-pages"
  runtime = "cloudfront-js-2.0"
  publish = true
  code    = <<-JS
    function handler(event) {
      var request = event.request;
      var last = request.uri.substring(request.uri.lastIndexOf("/") + 1);
      if (last.indexOf(".") === -1) { request.uri = "/index.html"; }
      return request;
    }
  JS
}

# The page's policy is one file, web/csp.json; the browser tests read the same one. The only thing added
# here is this console's own sign-in address, so the page can change its one-time code into a token.
locals {
  page_policy = [for rule in jsondecode(file("${path.module}/../../web/csp.json")) :
  startswith(rule, "connect-src ") && local.has_pool == 1 ? "${rule} ${local.sign_in_page}" : rule]
}

resource "aws_cloudfront_response_headers_policy" "site" {
  count = local.own_address
  name  = "${local.name}-console"
  security_headers_config {
    content_security_policy {
      content_security_policy = join("; ", local.page_policy)
      override                = true
    }
    content_type_options { override = true }
    frame_options {
      frame_option = "DENY"
      override     = true
    }
    referrer_policy {
      referrer_policy = "strict-origin-when-cross-origin"
      override        = true
    }
    strict_transport_security {
      access_control_max_age_sec = 31536000
      override                   = true
    }
  }
}

data "aws_cloudfront_cache_policy" "optimized" { name = "Managed-CachingOptimized" }
data "aws_cloudfront_response_headers_policy" "security" { name = "Managed-SecurityHeadersPolicy" }

# CloudFront passes the Authorization header on only when it is part of the cache key. Nothing is kept: the
# service answers every call with "no-store", and without that the time to keep it is still 0.
resource "aws_cloudfront_cache_policy" "api" {
  count       = local.own_address
  name        = "${local.name}-api"
  min_ttl     = 0
  default_ttl = 0
  max_ttl     = 1
  parameters_in_cache_key_and_forwarded_to_origin {
    headers_config {
      header_behavior = "whitelist"
      headers { items = ["Authorization"] }
    }
    cookies_config { cookie_behavior = "none" }
    query_strings_config { query_string_behavior = "none" }
  }
}

# The service gets the visitor's address from CloudFront, which a visitor cannot fake.
resource "aws_cloudfront_origin_request_policy" "api" {
  count = local.own_address
  name  = "${local.name}-api"
  headers_config {
    header_behavior = "whitelist"
    headers { items = ["CloudFront-Viewer-Address", "Content-Type", "Accept"] }
  }
  cookies_config { cookie_behavior = "none" }
  query_strings_config { query_string_behavior = "none" }
}

resource "aws_cloudfront_distribution" "site" {
  count               = local.own_address
  enabled             = true
  comment             = "${local.name}: console"
  default_root_object = "index.html"
  price_class         = "PriceClass_200" # includes India
  http_version        = "http2and3"

  origin {
    origin_id                = "site"
    domain_name              = aws_s3_bucket.site[0].bucket_regional_domain_name
    origin_access_control_id = aws_cloudfront_origin_access_control.site[0].id
  }

  origin {
    origin_id   = "api"
    domain_name = trimsuffix(trimprefix(aws_lambda_function_url.api.function_url, "https://"), "/")
    custom_origin_config {
      http_port                = 80
      https_port               = 443
      origin_protocol_policy   = "https-only"
      origin_ssl_protocols     = ["TLSv1.2"]
      origin_read_timeout      = 60 # the service sends a keep-alive every 10 seconds
      origin_keepalive_timeout = 60
    }
    custom_header {
      name  = "x-origin-verify"
      value = random_password.origin.result
    }
  }

  origin {
    origin_id   = "track-record"
    domain_name = var.track_record_host
    custom_origin_config {
      http_port              = 80
      https_port             = 443
      origin_protocol_policy = "https-only"
      origin_ssl_protocols   = ["TLSv1.2"]
    }
  }

  default_cache_behavior {
    target_origin_id           = "site"
    viewer_protocol_policy     = "redirect-to-https"
    allowed_methods            = ["GET", "HEAD"]
    cached_methods             = ["GET", "HEAD"]
    compress                   = true
    cache_policy_id            = data.aws_cloudfront_cache_policy.optimized.id
    response_headers_policy_id = aws_cloudfront_response_headers_policy.site[0].id
    function_association {
      event_type   = "viewer-request"
      function_arn = aws_cloudfront_function.pages[0].arn
    }
  }

  ordered_cache_behavior {
    path_pattern               = "/api/*"
    target_origin_id           = "api"
    viewer_protocol_policy     = "https-only"
    allowed_methods            = ["GET", "HEAD", "OPTIONS", "PUT", "POST", "PATCH", "DELETE"]
    cached_methods             = ["GET", "HEAD"]
    compress                   = false # nothing may wait for a buffer to fill
    cache_policy_id            = aws_cloudfront_cache_policy.api[0].id
    origin_request_policy_id   = aws_cloudfront_origin_request_policy.api[0].id
    response_headers_policy_id = data.aws_cloudfront_response_headers_policy.security.id
  }

  ordered_cache_behavior {
    path_pattern               = "/data/track_record.json"
    target_origin_id           = "track-record"
    viewer_protocol_policy     = "redirect-to-https"
    allowed_methods            = ["GET", "HEAD"]
    cached_methods             = ["GET", "HEAD"]
    compress                   = true
    cache_policy_id            = data.aws_cloudfront_cache_policy.optimized.id
    response_headers_policy_id = data.aws_cloudfront_response_headers_policy.security.id
  }

  restrictions {
    geo_restriction { restriction_type = "none" }
  }

  viewer_certificate { cloudfront_default_certificate = true }
}
