<?php
@ini_set('display_errors', '0');
// Inbox relay for the GitHub workflow inbox.yml (proves itself with a GitHub identity token; no stored secret).
// op=pull -> {"n": open items, "queue": <open items encrypted to the inbox task's key>, "pubkey": <this server's public key>}
// op=send -> r = replies encrypted to this server's key; sends them from hello@ and returns counts only.
require __DIR__ . '/_lib.php';
require __DIR__ . '/_gh_oidc.php';
header('Content-Type: application/json; charset=utf-8'); header('X-Robots-Tag: noindex'); header('Cache-Control: no-store');
$GLOBALS['sdo_t0'] = microtime(true);
// if PHP dies (timeout, memory, fatal) say why instead of returning an empty page; message only, no mail content
register_shutdown_function(function () {
    $e = error_get_last();
    if ($e && in_array($e['type'], [E_ERROR, E_PARSE, E_CORE_ERROR, E_COMPILE_ERROR, E_USER_ERROR], true) && empty($GLOBALS['sdo_sent'])) {
        echo json_encode(['fatal' => mb_substr(preg_replace('#/home/[^ ]*/#', '~/', $e['message']), 0, 300), 'file' => basename($e['file']), 'line' => $e['line'],
                          'secs' => round(microtime(true) - $GLOBALS['sdo_t0'], 1), 'mem_mb' => round(memory_get_peak_usage() / 1048576, 1)]);
    }
});
$tok = (string)($_POST['t'] ?? '');
if ($tok === '' || strlen($tok) > 6000 || !gh_oidc_check($tok, 'shelterdayout-inbox', ['inbox.yml'])) { http_response_code(404); exit; }
require dirname(__DIR__) . '/forms/_inbox.php';
$op = (string)($_POST['op'] ?? '');
try {
if ($op === 'pull') {
    try { inbox_backfill_log(); } catch (Throwable $e) { inbox_log('backfill error: ' . $e->getMessage()); }
    try { inbox_recover_dec20(); } catch (Throwable $e) { inbox_log('recover error: ' . $e->getMessage()); }
    try { inbox_relog_recovered(); } catch (Throwable $e) { inbox_log('relog error: ' . $e->getMessage()); }
    try { inbox_reopen_relog(); } catch (Throwable $e) { inbox_log('reopen error: ' . $e->getMessage()); }
    try { inbox_recover_forms(); } catch (Throwable $e) { inbox_log('recover forms error: ' . $e->getMessage()); }
    // messages the mail pipe could not handle are kept in inbox_failed/; try each again (at most 3 times), then leave it for a person
    foreach (glob(sdo_private() . '/inbox_failed/*.eml') ?: [] as $f) {
        $tries = (int)@file_get_contents($f . '.tries');
        if ($tries >= 3) continue;
        @file_put_contents($f . '.tries', (string)($tries + 1));
        try { $r = inbox_receive((string)@file_get_contents($f)); inbox_log(' received (retry) -> ' . preg_replace('/ .*/', '', (string)$r)); @unlink($f); @unlink($f . '.tries'); }
        catch (Throwable $e) { @file_put_contents(sdo_private() . '/inbox_error.log', gmdate('c') . ' retry ' . $e->getMessage() . "\n", FILE_APPEND); }
    }
    $open = array_values(array_filter(inbox_load(), fn($x) => ($x['status'] ?? '') === 'open'));
    // what the mail pipe did in the last 24 hours, as counts only (the workflow log is public: no names, no text)
    $mail = ['received' => 0, 'replied' => 0, 'queued' => 0, 'auto' => 0, 'own' => 0, 'optout' => 0, 'other' => 0, 'last_queued' => null, 'last_any' => null];
    $since = gmdate('c', time() - 86400);
    foreach (array_slice(@file(sdo_private() . '/inbox.log', FILE_IGNORE_NEW_LINES) ?: [], -400) as $ln) {
        $ts = substr($ln, 0, 25); if ($ts < $since) continue;
        $mail['last_any'] = $ts;
        if (strpos($ln, ' queued ') !== false) { $mail['queued']++; $mail['last_queued'] = $ts;
            // what kind of message it was, by its subject line only (no names, addresses or wording leave the server)
            $sj = (string)substr($ln, (int)strpos($ln, ': ', 30) + 2);
            $kind = stripos($sj, 'listed free on PetRescueNearMe') !== false ? 'rescue answering the "you are listed" email'
                : (stripos($sj, 'New outing request') !== false ? 'shelter answering an outing request'
                : (strpos($sj, '[PetRescueNearMe]') !== false ? 'rescue site contact form'
                : (preg_match('/listed|badge|featured on|yearly hello|free listing/i', $sj) ? 'shelter answering our listing email'
                : (preg_match('/story idea|pitch|press/i', $sj) ? 'press answering a pitch'
                : (preg_match('/^\s*(re|fwd?):/i', $sj) ? 'reply to another of our emails' : 'new message written to us')))));
            $mail['queued_kinds'][] = substr($ts, 5, 11) . ' ' . $kind; }
        elseif (strpos($ln, ' received -> ') !== false) { $mail['received']++; $k = trim(substr($ln, strpos($ln, '-> ') + 3)); $mail['outcomes'][$k] = ($mail['outcomes'][$k] ?? 0) + 1; $mail['recent'][] = substr($ts, 11, 5) . ' ' . $k; }
        elseif (strpos($ln, ' bounce-why ') !== false) { $w = mb_substr(preg_replace('/\d{1,3}(\.\d{1,3}){3}|[0-9a-f]{10,}/i', '#', substr($ln, strpos($ln, 'bounce-why ') + 11)), 0, 150); $mail['bounce_why'][$w] = ($mail['bounce_why'][$w] ?? 0) + 1; }
        elseif (strpos($ln, ' replied ') !== false) $mail['replied']++;
        elseif (strpos($ln, 'auto-reply filed') !== false) $mail['auto']++;
        elseif (strpos($ln, 'ignored own mail') !== false) $mail['own']++;
        elseif (strpos($ln, 'opt') !== false) $mail['optout']++;
        else $mail['other']++;
    }
    $mail['recent'] = array_slice($mail['recent'] ?? [], -12);
    $mail['queued_kinds'] = array_slice($mail['queued_kinds'] ?? [], -10);
    if (!empty($mail['bounce_why'])) { arsort($mail['bounce_why']); $mail['bounce_why'] = array_slice($mail['bounce_why'], 0, 8, true); }
    $mail['pipe_errors'] = 0;
    $all = @file(sdo_private() . '/inbox_error.log', FILE_IGNORE_NEW_LINES) ?: []; $mail['pipe_errors_all_time'] = count($all); $mail['pipe_errors_first'] = $all ? substr($all[0], 0, 25) : null; $mail['pipe_errors_iconv'] = count(array_filter($all, fn($l) => strpos($l, 'iconv') !== false)); $mail['failed_kept'] = count(glob(sdo_private() . '/inbox_failed/*.eml') ?: []); $mail['pipe_error_times'] = array_map(fn($l) => substr($l, 0, 25), array_slice($all, -40)); $ar = glob(sdo_private() . '/inbox_archive/*/*.eml') ?: []; $mail['archived'] = count($ar); $mail['recover_dec20'] = json_decode((string)@file_get_contents(sdo_private() . '/inbox_recover_dec20.json'), true);  $mail['recover_forms'] = json_decode((string)@file_get_contents(sdo_private() . '/inbox_recover_forms2.json'), true); $mail['archived_last'] = $ar ? basename(end($ar)) : null;
    foreach (glob(sdo_private() . '/inbox_archive/*', GLOB_ONLYDIR) ?: [] as $dir) if (basename($dir) < gmdate('Y-m', strtotime('-13 months'))) { foreach (glob($dir . '/*') ?: [] as $f) @unlink($f); @rmdir($dir); }
    foreach (array_slice(@file(sdo_private() . '/inbox_error.log', FILE_IGNORE_NEW_LINES) ?: [], -100) as $ln) if (substr($ln, 0, 25) >= $since) { $mail['pipe_errors']++; $mail['pipe_error_last'] = mb_substr(preg_replace('/[\w.+-]+@[\w.-]+\.\w+/', '***', $ln), 0, 220); }
    $mail['pipe_last_run'] = ($t = @filemtime(sdo_private() . '/inbox_queue.json')) ? gmdate('c', $t) : null;
    $ans = ['n' => count($open), 'h' => substr(hash('sha256', json_encode(array_column($open, 'id'))), 0, 16), 'queue' => inbox_encrypt_for_task(json_encode($open, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES | JSON_INVALID_UTF8_SUBSTITUTE)), 'pubkey' => inbox_server_pub(), 'mail24h' => $mail, 'traffic' => (function () { try { require_once __DIR__ . '/_traffic.php'; return sdo_traffic_summary(); } catch (Throwable $e) { return null; } })()];
    $js = json_encode($ans, JSON_UNESCAPED_SLASHES | JSON_INVALID_UTF8_SUBSTITUTE | JSON_PARTIAL_OUTPUT_ON_ERROR);
    if ($js === false || $js === '') { $why = json_last_error_msg(); unset($ans['traffic']); $ans['traffic_error'] = $why; $js = json_encode($ans, JSON_INVALID_UTF8_SUBSTITUTE | JSON_PARTIAL_OUTPUT_ON_ERROR) ?: json_encode(['fatal' => 'could not encode the answer: ' . $why]); }
    echo $js;
    $GLOBALS['sdo_sent'] = 1;
    // the answer is complete; now do the hourly outreach sending (badge emails, press pitches) after the
    // response has gone out, so slow mail sends can never time out or blank the relay's reply
    if (function_exists('fastcgi_finish_request')) { @fastcgi_finish_request(); } else { @ob_end_flush(); @flush(); }
    @ignore_user_abort(true); @set_time_limit(120);
    try { require_once dirname(__DIR__) . '/forms/_retry.php'; retry_tick(); } catch (Throwable $e) { inbox_log('retry error: ' . $e->getMessage()); }
    try { require_once dirname(__DIR__) . '/forms/_outreach.php'; outreach_tick(); } catch (Throwable $e) { inbox_log('outreach error: ' . $e->getMessage()); }
} elseif ($op === 'send') {
    $p = inbox_decrypt_from_task((string)($_POST['r'] ?? ''));
    $items = $p === null ? null : json_decode($p, true);
    if (!is_array($items)) { http_response_code(400); echo json_encode(['error' => 'could not read replies']); exit; }
    echo json_encode(inbox_apply_replies($items));
} else { http_response_code(400); echo '{}'; }
} catch (Throwable $e) { http_response_code(500); echo json_encode(['error' => get_class($e) . ': ' . $e->getMessage() . ' @' . basename($e->getFile()) . ':' . $e->getLine(), 'openssl' => (string)openssl_error_string()]); }
