<?php
@ini_set('display_errors', '0');
// Read-only traffic summary for both sites, for Claude's cloud tasks (works with Ward's laptop off).
// Only the shelterdayout repo's traffic.yml workflow can read it: it proves itself with a GitHub identity token. Aggregates only.
require __DIR__ . '/_lib.php';
require __DIR__ . '/_gh_oidc.php';
header('Content-Type: application/json; charset=utf-8'); header('X-Robots-Tag: noindex'); header('Cache-Control: no-store');
$tok = (string)($_POST['t'] ?? '');
if ($tok === '' || strlen($tok) > 6000 || !gh_oidc_check($tok, 'shelterdayout-traffic', ['traffic.yml'])) { http_response_code(404); exit; }
require __DIR__ . '/_traffic.php';
echo json_encode(sdo_traffic_summary(), JSON_UNESCAPED_SLASHES | JSON_INVALID_UTF8_SUBSTITUTE | JSON_PARTIAL_OUTPUT_ON_ERROR);
