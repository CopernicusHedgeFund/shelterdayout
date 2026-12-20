#!/usr/local/bin/php -q
<?php
// cPanel forwarder target: hello@shelterdayout.com -> "Pipe to a Program" -> public_html/shelterdayout.com/forms/_inbox_mail.php
// Must stay executable (755). Never prints anything: any output would bounce the mail back to the sender.
if (PHP_SAPI !== 'cli') { http_response_code(404); exit; }
ob_start();
$raw = '';
try { require __DIR__ . '/_inbox.php'; $raw = stream_get_contents(STDIN); if ($raw) { $r = inbox_receive($raw); inbox_log(' received -> ' . preg_replace('/ .*/', '', (string)$r)); } }
catch (Throwable $e) {
    $p = dirname(__DIR__, 3) . '/sdo_private';
    @file_put_contents($p . '/inbox_error.log', gmdate('c') . ' ' . $e->getMessage() . "\n", FILE_APPEND);
    // keep the message so it is not lost; the next relay pull tries it again (api/inbox.php, inbox_retry_failed)
    if ($raw) { @mkdir($p . '/inbox_failed', 0700); @file_put_contents($p . '/inbox_failed/' . gmdate('Ymd\THis') . '-' . substr(md5($raw), 0, 8) . '.eml', $raw); }
}
ob_end_clean();
exit(0);
