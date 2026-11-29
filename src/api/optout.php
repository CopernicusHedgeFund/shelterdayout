<?php
@ini_set('display_errors', '0');
// One-click unsubscribe for outreach emails: /api/optout.php?e=<base64url email>&k=<signature>
// Adds the address to sdo_private/optouts.txt, which every automatic email checks first.
require __DIR__ . '/_lib.php';
header('X-Robots-Tag: noindex'); header('Cache-Control: no-store');
$e = strtolower(trim((string)base64_decode(strtr((string)($_GET['e'] ?? ''), '-_', '+/'))));
$k = (string)($_GET['k'] ?? '');
$ok = filter_var($e, FILTER_VALIDATE_EMAIL) && hash_equals(substr(hash_hmac('sha256', $e, sdo_secret()), 0, 20), $k);
if ($ok) {
    $f = sdo_private() . '/optouts.txt';
    $have = array_map('strtolower', array_map('trim', @file($f) ?: []));
    if (!in_array($e, $have, true)) @file_put_contents($f, "$e\n", FILE_APPEND | LOCK_EX);
    @file_put_contents(sdo_private() . '/outreach.log', gmdate('c') . " optout via link $e\n", FILE_APPEND | LOCK_EX);
}
if ($_SERVER['REQUEST_METHOD'] === 'POST') { http_response_code($ok ? 200 : 400); exit; }  // List-Unsubscribe-Post one-click
header('Content-Type: text/html; charset=utf-8');
echo '<!DOCTYPE html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Unsubscribed</title></head>'
   . '<body style="font-family:Helvetica,Arial,sans-serif;background:#fffaf2;color:#2b2d42;padding:40px 20px;text-align:center">'
   . ($ok ? '<h1>You\'re unsubscribed</h1><p>We won\'t send this address any more emails. Sorry for the bother, and thank you for helping animals.</p>'
          : '<h1>Link not recognized</h1><p>Reply "stop" to our email, or write to <a href="mailto:hello@shelterdayout.com">hello@shelterdayout.com</a>, and we\'ll remove you.</p>')
   . '<p><a href="https://shelterdayout.com/" style="color:#2a9d8f">ShelterDayOut.com</a></p></body></html>';
