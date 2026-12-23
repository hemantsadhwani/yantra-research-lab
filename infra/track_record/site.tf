resource "aws_s3_bucket" "site" {
  bucket_prefix = "${var.name}-"
  force_destroy = true
}

resource "aws_s3_bucket_public_access_block" "site" {
  bucket                  = aws_s3_bucket.site.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_server_side_encryption_configuration" "site" {
  bucket = aws_s3_bucket.site.id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

# Page files are NOT managed here: infra/console/publish.sh uploads the console from web/, and the
# Lambda owns data/track_record.json. Terraform owns the bucket, the distribution and the access rules.

# The pages are paths, not files: a path without a file extension is served index.html.
resource "aws_cloudfront_function" "index" {
  name    = "${var.name}-index"
  runtime = "cloudfront-js-2.0"
  comment = "Page paths get index.html"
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

resource "aws_cloudfront_origin_access_control" "site" {
  name                              = var.name
  origin_access_control_origin_type = "s3"
  signing_behavior                  = "always"
  signing_protocol                  = "sigv4"
}

# The live study's service is made by infra/console with environment=prod.
data "terraform_remote_state" "console" {
  backend = "s3"
  config = {
    bucket  = var.state_bucket
    key     = "yantra/prod/console.tfstate"
    region  = var.region
    profile = var.aws_profile
  }
}

# The page's policy is one file, web/csp.json; the browser tests read the same one.
resource "aws_cloudfront_response_headers_policy" "site" {
  name = "${var.name}-console"
  security_headers_config {
    content_security_policy {
      content_security_policy = join("; ", jsondecode(file("${path.module}/../../web/csp.json")))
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

# The service gets the visitor's address from CloudFront, which a visitor cannot fake.
resource "aws_cloudfront_origin_request_policy" "api" {
  name = "${var.name}-api"
  headers_config {
    header_behavior = "whitelist"
    headers { items = ["CloudFront-Viewer-Address", "Content-Type", "Accept"] }
  }
  cookies_config { cookie_behavior = "none" }
  query_strings_config { query_string_behavior = "none" }
}

resource "aws_cloudfront_distribution" "site" {
  enabled             = true
  comment             = "yantra site: console + track record"
  default_root_object = "index.html"
  price_class         = "PriceClass_200" # includes India edge locations

  origin {
    domain_name              = aws_s3_bucket.site.bucket_regional_domain_name
    origin_id                = "site"
    origin_access_control_id = aws_cloudfront_origin_access_control.site.id
  }

  origin {
    origin_id   = "api"
    domain_name = trimsuffix(trimprefix(data.terraform_remote_state.console.outputs.function_url, "https://"), "/")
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
      value = sensitive(data.terraform_remote_state.console.outputs.origin_secret) # keep it out of the plan's text
    }
  }

  default_cache_behavior {
    target_origin_id           = "site"
    viewer_protocol_policy     = "redirect-to-https"
    allowed_methods            = ["GET", "HEAD"]
    cached_methods             = ["GET", "HEAD"]
    compress                   = true
    cache_policy_id            = "658327ea-f89d-4fab-a63d-7e88639e58f6" # Managed-CachingOptimized (honours max-age)
    response_headers_policy_id = aws_cloudfront_response_headers_policy.site.id

    function_association {
      event_type   = "viewer-request"
      function_arn = aws_cloudfront_function.index.arn
    }
  }

  # No custom error pages: they would replace the service's own error replies too.
  ordered_cache_behavior {
    path_pattern               = "/api/*"
    target_origin_id           = "api"
    viewer_protocol_policy     = "https-only"
    allowed_methods            = ["GET", "HEAD", "OPTIONS", "PUT", "POST", "PATCH", "DELETE"]
    cached_methods             = ["GET", "HEAD"]
    compress                   = false                                  # nothing may wait for a buffer to fill
    cache_policy_id            = "4135ea2d-6df8-44a3-9df3-4b5a84be39ad" # Managed-CachingDisabled
    origin_request_policy_id   = aws_cloudfront_origin_request_policy.api.id
    response_headers_policy_id = "67f7725c-6f97-4210-82d7-5512b31e9d03" # Managed-SecurityHeadersPolicy
  }

  restrictions {
    geo_restriction {
      restriction_type = "none"
    }
  }

  viewer_certificate {
    cloudfront_default_certificate = true
  }
}

data "aws_iam_policy_document" "site" {
  statement {
    sid       = "CloudFrontReadOnly"
    actions   = ["s3:GetObject"]
    resources = ["${aws_s3_bucket.site.arn}/*"]
    principals {
      type        = "Service"
      identifiers = ["cloudfront.amazonaws.com"]
    }
    condition {
      test     = "StringEquals"
      variable = "AWS:SourceArn"
      values   = [aws_cloudfront_distribution.site.arn]
    }
  }
}

resource "aws_s3_bucket_policy" "site" {
  bucket = aws_s3_bucket.site.id
  policy = data.aws_iam_policy_document.site.json
}
