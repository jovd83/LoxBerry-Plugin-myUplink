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

my $cgi   = CGI->new;
my $code  = $cgi->param('code');
my $error = $cgi->param('error');

my $cfgfile = "$lbpconfigdir/myuplink.json";
my $jsonobj = LoxBerry::JSON->new();
my $cfg     = $jsonobj->open(filename => $cfgfile);

LoxBerry::Web::lbheader("myUplink Bridge – Authorization", "https://wiki.loxberry.de/", "");
print "<div class='content'>\n";

if ($error) {
    print "<p style='color:#b00'><b>Authorization failed:</b> "
        . $cgi->escapeHTML($error) . "</p>\n";
} elsif (!$code) {
    print "<p style='color:#b00'><b>No authorization code received.</b></p>\n";
} else {
    # api.myuplink.com is behind Cloudflare. Cloudflare blocks the default
    # LWP::UserAgent string (returns 403 / error 1010). A realistic
    # User-Agent and an explicit Content-Type bypass the bot filter.
    my $ua = LWP::UserAgent->new(timeout => 30);
    $ua->agent("Mozilla/5.0 (compatible; LoxBerry-myUplink/1.0; +https://loxberry.de)");
    $ua->default_header("Accept" => "application/json");

    my $body =   "grant_type=authorization_code"
               . "&code="          . $cgi->escape($code)
               . "&redirect_uri="  . $cgi->escape($cfg->{Main}{redirecturi}  // '')
               . "&client_id="     . $cgi->escape($cfg->{Main}{clientid}     // '')
               . "&client_secret=" . $cgi->escape($cfg->{Main}{clientsecret} // '');

    my $resp = $ua->post(
        "https://api.myuplink.com/oauth/token",
        "Content-Type" => "application/x-www-form-urlencoded",
        Content        => $body,
    );

    if ($resp->is_success) {
        my $data = eval { JSON::decode_json($resp->decoded_content) } || {};
        if ($data->{access_token} && $data->{refresh_token}) {
            my $tokens = {
                access_token  => $data->{access_token},
                refresh_token => $data->{refresh_token},
                expires_at    => time() + ($data->{expires_in} // 3600),
            };
            my $tf = "$lbpconfigdir/tokens.json";
            if (open(my $fh, '>', $tf)) {
                print $fh JSON::encode_json($tokens);
                close($fh);
                chmod 0600, $tf;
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
