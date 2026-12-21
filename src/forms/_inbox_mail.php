#!/usr/local/bin/php -q
<?php
// cPanel forwarder target: hello@shelterdayout.com -> "Pipe to a Program" -> public_html/shelterdayout.com/forms/_inbox_mail.php
// Must stay executable (755). Never prints anything: any output would bounce the mail back to the sender.
if (PHP_SAPI !== 'cli') { http_response_code(404); exit; }
ob_start();
// Ward, Dec 20 2026: "those emails should be stored somewhere". Every message is written to the private archive FIRST,
// before any other code runs, so nothing that reaches the address can ever be lost again (kept 365 days).
$raw = (string)stream_get_contents(STDIN);
if ($raw !== '') {
    $arch = dirname(__DIR__, 3) . '/sdo_private/inbox_archive/' . gmdate('Y-m');
    if (!is_dir($arch)) @mkdir($arch, 0700, true);
    @file_put_contents($arch . '/' . gmdate('Ymd\THis') . '-' . substr(md5($raw), 0, 10) . '.eml', $raw);
}
try { require __DIR__ . '/_inbox.php'; if ($raw) { $r = inbox_receive($raw); inbox_log(' received -> ' . preg_replace('/ .*/', '', (string)$r)); } }
catch (Throwable $e) {
    $p = dirname(__DIR__, 3) . '/sdo_private';
    @file_put_contents($p . '/inbox_error.log', gmdate('c') . ' ' . $e->getMessage() . "\n", FILE_APPEND);
    // keep the message so it is not lost; the next relay pull tries it again (api/inbox.php, inbox_retry_failed)
    if ($raw) { @mkdir($p . '/inbox_failed', 0700); @file_put_contents($p . '/inbox_failed/' . gmdate('Ymd\THis') . '-' . substr(md5($raw), 0, 8) . '.eml', $raw); }
}
ob_end_clean();
exit(0);
