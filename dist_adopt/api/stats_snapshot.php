<?php
// Runs on the server at each hourly deploy (.cpanel.yml), CLI only. Writes the aggregate traffic and impact summary
// (counts only, no visitor details) to /stats/latest.json so cloud tasks can read it with a plain page fetch,
// without GitHub runners having to get past the host's bot check.
if (php_sapi_name() !== 'cli') { http_response_code(404); exit; }
@ini_set('display_errors', '0');
require __DIR__ . '/_lib.php';
require __DIR__ . '/_traffic.php';
$dir = dirname(__DIR__) . '/stats';
@mkdir($dir, 0755, true);
@file_put_contents("$dir/.htaccess", "Header set X-Robots-Tag \"noindex\"\nHeader set Cache-Control \"no-store\"\n");
$tmp = "$dir/latest.json.tmp";
file_put_contents($tmp, json_encode(sdo_traffic_summary(), JSON_UNESCAPED_SLASHES));
rename($tmp, "$dir/latest.json");
echo "stats written\n";
