output "url" {
  value = "https://${aws_cloudfront_distribution.site.domain_name}"
}

output "site_bucket" {
  value = aws_s3_bucket.site.id
}

output "distribution_id" {
  value = aws_cloudfront_distribution.site.id
}

output "function_url" {
  description = "For the check that a direct call is refused."
  value       = aws_lambda_function_url.api.function_url
}
