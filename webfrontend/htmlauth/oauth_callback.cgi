#!/usr/bin/perl
# myUplink Bridge – OAuth2 authorization-code callback.
# myUplink redirects here with ?code=...; we exchange it for access + refresh
# tokens and store them in $lbpconfigdir/tokens.json (mode 0600).

use strict;
use warnings;
use CGI;
use LWP::UserAgent;
use LoxBerry::System;
use LoxBerry::Web;
use LoxBerry::JSON;

eval { require JSON; };
if ($@) {
    die "JSON Perl module not available: $@";
}

my $cgi         = CGI->new;
my $code        = $cgi->param('code');
my $error       = $cgi->param('error');
my $state_param = $cgi->param('state') // '';

my $cfgfile = "$lbpconfigdir/myuplink.json";
my $jsonobj = LoxBerry::JSON->new();
my $cfg     = $jsonobj->open(filename => $cfgfile);

# Validate state nonce (CSRF protection). Read and immediately delete the
# one-use nonce written by index.cgi when the authorize URL was rendered.
my $state_file = "$lbpconfigdir/oauth_state.tmp";
my $expected   = '';
if (open(my $sf, '<', $state_file)) {
    local $/; chomp($expected = <$sf> // ''); close($sf);
}
unlink $state_file;

my $state_ok = ($state_param ne '' && $expected ne '' && $state_param eq $expected);

LoxBerry::Web::lbheader("myUplink Bridge – Authorization", "https://wiki.loxberry.de/", "");
print "<div class='content'>\n";

if (!$state_ok) {
    print "<p style='color:#b00'><b>Authorization failed: invalid state parameter.</b> "
        . "This may indicate a CSRF attempt. Please go back and try again.</p>\n";
} elsif ($error) {
    print "<p style='color:#b00'><b>Authorization failed:</b> "
        . $cgi->escapeHTML($error) . "</p>\n";
} elsif (!$code) {
    print "<p style='color:#b00'><b>No authorization code received.</b></p>\n";
} else {
    # myUplink requires client credentials as HTTP Basic Auth (client_secret_basic),
    # NOT in the POST body (client_secret_post). Sending them in the body returns
    # 400 invalid_client. api.myuplink.com also sits behind Cloudflare which blocks
    # the default LWP User-Agent (403 / error 1010), so we set a realistic one.
    use MIME::Base64 qw(encode_base64);

    my $client_id     = $cfg->{Main}{clientid}     // '';
    my $client_secret = $cfg->{Main}{clientsecret} // '';
    my $basic         = encode_base64("$client_id:$client_secret", '');

    my $ua = LWP::UserAgent->new(timeout => 30);
    $ua->agent("Mozilla/5.0 (compatible; LoxBerry-myUplink/1.0; +https://loxberry.de)");

    my $body = "grant_type=authorization_code"
             . "&code="         . $cgi->escape($code)
             . "&redirect_uri=" . $cgi->escape($cfg->{Main}{redirecturi} // '');

    my $resp = $ua->post(
        "https://api.myuplink.com/oauth/token",
        "Authorization" => "Basic $basic",
        "Content-Type"  => "application/x-www-form-urlencoded",
        "Accept"        => "application/json",
        Content         => $body,
    );

    if ($resp->is_success) {
        my $data = eval { JSON::decode_json($resp->decoded_content) } || {};
        if ($data->{access_token} && $data->{refresh_token}) {
            my $tokens = {
                access_token  => $data->{access_token},
                refresh_token => $data->{refresh_token},
                expires_at    => time() + ($data->{expires_in} // 3600),
            };
            my $tf  = "$lbpconfigdir/tokens.json";
            my $tmp = "$tf.tmp";
            if (open(my $fh, '>', $tmp)) {
                print $fh JSON::encode_json($tokens);
                close($fh);
                chmod 0600, $tmp;
                rename($tmp, $tf);
                print "<p style='color:green'><b>&#10003; Connected to myUplink.</b> "
                    . "Tokens stored.</p>\n";
            } else {
                print "<p style='color:#b00'><b>Could not write tokens file: $!</b></p>\n";
            }
        } else {
            print "<p style='color:#b00'><b>Token response missing fields.</b></p>\n";
            print "<pre>" . $cgi->escapeHTML($resp->decoded_content) . "</pre>\n";
        }
    } else {
        print "<p style='color:#b00'><b>Token exchange failed:</b> "
            . $cgi->escapeHTML($resp->status_line) . "</p>\n";
        print "<pre>" . $cgi->escapeHTML($resp->decoded_content) . "</pre>\n";
    }
}

print "<p><a href='index.cgi'><button type='button'>Back to settings</button></a></p>\n";
print "</div>\n";
LoxBerry::Web::lbfooter();
exit 0;
