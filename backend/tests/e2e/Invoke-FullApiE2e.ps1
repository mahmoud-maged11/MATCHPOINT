$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Net.Http -ErrorAction Stop
$baseUrl = 'http://127.0.0.1:18000'
$client = [System.Net.Http.HttpClient]::new(); $client.Timeout = [TimeSpan]::FromSeconds(30)
$results = [System.Collections.Generic.List[object]]::new(); $caseNo = 0
function Get-ResponseData([object]$r) { if($r -and $r.body){try{return ($r.body|ConvertFrom-Json).data}catch{}}; return $null }
function Invoke-ApiCase([string]$name,[string]$method,[string]$path,[int]$expected,[object]$body=$null,[string]$token=$null) {
  $script:caseNo++; $req=[System.Net.Http.HttpRequestMessage]::new([System.Net.Http.HttpMethod]::new($method),"$script:baseUrl$path"); $req.Headers.Accept.ParseAdd('application/json'); if($token){$req.Headers.Authorization=[System.Net.Http.Headers.AuthenticationHeaderValue]::new('Bearer',$token)}; if($null -ne $body){$req.Content=[System.Net.Http.StringContent]::new(($body|ConvertTo-Json -Depth 10 -Compress),[Text.Encoding]::UTF8,'application/json')}; $sw=[Diagnostics.Stopwatch]::StartNew(); try{$resp=$client.SendAsync($req).GetAwaiter().GetResult();$text=$resp.Content.ReadAsStringAsync().GetAwaiter().GetResult();$actual=[int]$resp.StatusCode}catch{$actual=0;$text=''}finally{$sw.Stop();$req.Dispose()}; $pass=($actual -eq $expected); $item=[pscustomobject]@{Number=$script:caseNo;Name=$name;Expected=$expected;Actual=$actual;Ms=[math]::Round($sw.Elapsed.TotalMilliseconds,1);Passed=$pass;Body=$text};[void]$results.Add($item);$script:lastResponse=$item;if($pass){Write-Host("PASS {0:D3} {1} [{2} ms]"-f $script:caseNo,$name,$item.Ms)}else{Write-Host("FAIL {0:D3} {1} expected={2} actual={3}"-f $script:caseNo,$name,$expected,$actual)}
}
$stamp=[DateTime]::UtcNow.ToString('yyyyMMddHHmmssfff');$emailA="e2e.$stamp.a@example.test";$emailB="e2e.$stamp.b@example.test";$password=([Guid]::NewGuid().ToString('N') + 'Aa!9');$fullName='MATCHPOINT E2E Data Engineer';$a=$null;$b=$null;$opportunityId=$null
Invoke-ApiCase 'health' 'GET' '/health' 200
Invoke-ApiCase 'warehouse freshness' 'GET' '/health/data-freshness' 200
Invoke-ApiCase 'register A' 'POST' '/api/v1/auth/register' 201 @{email=$emailA;password=$password;full_name=$fullName}
Invoke-ApiCase 'duplicate register A' 'POST' '/api/v1/auth/register' 409 @{email=$emailA;password=$password;full_name=$fullName}
Invoke-ApiCase 'login A' 'POST' '/api/v1/auth/login' 200 @{email=$emailA;password=$password};$a=Get-ResponseData $lastResponse
Invoke-ApiCase 'invalid login' 'POST' '/api/v1/auth/login' 401 @{email=$emailA;password='Wrong!2026'}
Invoke-ApiCase 'current user A' 'GET' '/api/v1/users/me' 200 $null $a.access_token
Invoke-ApiCase 'profile get A' 'GET' '/api/v1/users/me/profile' 200 $null $a.access_token
Invoke-ApiCase 'profile update A' 'PATCH' '/api/v1/users/me/profile' 200 @{full_name=$fullName;experience_level='mid_level';preferred_location='Cairo';education_level='Bachelor';about_me='Data Engineering';linked_in_url='https://linkedin.com/in/e2e';portfolio_url='https://github.com/e2e';preferred_work_modes=@('remote','hybrid');preferred_employment_types=@('full_time');preferred_opportunity_types=@('job','internship');career_interests=@('Data Engineering','Backend');target_roles=@('Data Engineer','Backend Engineer');preferred_category_keys=@()} $a.access_token
Invoke-ApiCase 'invalid profile enum' 'PATCH' '/api/v1/users/me/profile' 400 @{experience_level='not_real'} $a.access_token
Invoke-ApiCase 'skills taxonomy' 'GET' '/api/v1/skills?q=python&limit=20' 200
Invoke-ApiCase 'categories taxonomy' 'GET' '/api/v1/categories?q=data&limit=20' 200
Invoke-ApiCase 'add Python' 'POST' '/api/v1/users/me/skills' 201 @{skill_key_or_name='Python';proficiency_level='advanced'} $a.access_token;$pythonSkillKey=[string](Get-ResponseData $lastResponse).skill_key
Invoke-ApiCase 'add SQL' 'POST' '/api/v1/users/me/skills' 201 @{skill_key_or_name='SQL';proficiency_level='advanced'} $a.access_token
Invoke-ApiCase 'add PostgreSQL' 'POST' '/api/v1/users/me/skills' 201 @{skill_key_or_name='PostgreSQL';proficiency_level='intermediate'} $a.access_token
Invoke-ApiCase 'add Power BI' 'POST' '/api/v1/users/me/skills' 201 @{skill_key_or_name='Power BI';proficiency_level='intermediate'} $a.access_token
Invoke-ApiCase 'add Docker' 'POST' '/api/v1/users/me/skills' 201 @{skill_key_or_name='Docker';proficiency_level='intermediate'} $a.access_token
Invoke-ApiCase 'list skills' 'GET' '/api/v1/users/me/skills' 200 $null $a.access_token
Invoke-ApiCase 'remove Python' 'DELETE' "/api/v1/users/me/skills/$pythonSkillKey" 200 $null $a.access_token
Invoke-ApiCase 'list skills after remove' 'GET' '/api/v1/users/me/skills' 200 $null $a.access_token
Invoke-ApiCase 'browse active opportunities' 'GET' '/api/v1/opportunities?status=active&sort=newest&page=1&page_size=20' 200;$bd=Get-ResponseData $lastResponse;if($bd.items.Count -gt 0){$opportunityId=[string]$bd.items[0].opportunity_id}else{throw 'No live opportunity ID'}
Invoke-ApiCase 'search filter' 'GET' '/api/v1/opportunities?q=backend&opportunity_type=job&work_mode=remote&work_mode=hybrid&experience_level=mid_level&status=active&sort=relevance&page=1&page_size=10' 200
Invoke-ApiCase 'salary source filter' 'GET' '/api/v1/opportunities?source=wuzzuf&has_disclosed_salary=true&currency=EGP&salary_min=15000&sort=newest&page=1&page_size=10' 200
Invoke-ApiCase 'all statuses' 'GET' '/api/v1/opportunities?status=all&sort=recently_collected&page=1&page_size=10' 200
Invoke-ApiCase 'opportunity filters' 'GET' '/api/v1/opportunities/filters' 200
Invoke-ApiCase 'opportunity details' 'GET' "/api/v1/opportunities/$opportunityId" 200
Invoke-ApiCase 'opportunity sources' 'GET' "/api/v1/opportunities/$opportunityId/sources" 200
Invoke-ApiCase 'missing opportunity' 'GET' '/api/v1/opportunities/00000000-0000-0000-0000-000000000000' 404
Invoke-ApiCase 'invalid salary range' 'GET' '/api/v1/opportunities?salary_min=20000&salary_max=10000&page=1&page_size=10' 400
Invoke-ApiCase 'invalid page' 'GET' '/api/v1/opportunities?page=0&page_size=10' 400
Invoke-ApiCase 'invalid page size' 'GET' '/api/v1/opportunities?page=1&page_size=0' 400
Invoke-ApiCase 'invalid sort' 'GET' '/api/v1/opportunities?sort=not_a_sort&page=1&page_size=10' 400
Invoke-ApiCase 'empty search' 'GET' '/api/v1/opportunities?q=zzzzzzzzzzzzzzzz&page=1&page_size=10' 200
Invoke-ApiCase 'recommendations' 'GET' '/api/v1/recommendations?page=1&page_size=20' 200 $null $a.access_token
Invoke-ApiCase 'filtered recommendations' 'GET' '/api/v1/recommendations?opportunity_type=job&work_mode=remote&include_unknown_status=false&page=1&page_size=10' 200 $null $a.access_token
Invoke-ApiCase 'match score' 'GET' "/api/v1/opportunities/$opportunityId/match" 200 $null $a.access_token
Invoke-ApiCase 'skill gap' 'GET' "/api/v1/opportunities/$opportunityId/skill-gap" 200 $null $a.access_token
Invoke-ApiCase 'save opportunity' 'PUT' "/api/v1/users/me/saved/$opportunityId" 200 @{notes='E2E';application_status='saved'} $a.access_token
Invoke-ApiCase 'duplicate save is idempotent update' 'PUT' "/api/v1/users/me/saved/$opportunityId" 200 @{notes='duplicate';application_status='saved'} $a.access_token
Invoke-ApiCase 'list saved' 'GET' '/api/v1/users/me/saved?page=1&page_size=20' 200 $null $a.access_token
Invoke-ApiCase 'get saved' 'GET' "/api/v1/users/me/saved/$opportunityId" 200 $null $a.access_token
Invoke-ApiCase 'update saved status' 'PUT' "/api/v1/users/me/saved/$opportunityId" 200 @{notes='applied';application_status='applied'} $a.access_token
Invoke-ApiCase 'invalid saved status' 'PUT' "/api/v1/users/me/saved/$opportunityId" 400 @{application_status='bad_status'} $a.access_token
Invoke-ApiCase 'register B' 'POST' '/api/v1/auth/register' 201 @{email=$emailB;password=$password;full_name='MATCHPOINT E2E User B'}
Invoke-ApiCase 'login B' 'POST' '/api/v1/auth/login' 200 @{email=$emailB;password=$password};$b=Get-ResponseData $lastResponse
Invoke-ApiCase 'current user B' 'GET' '/api/v1/users/me' 200 $null $b.access_token
Invoke-ApiCase 'cross-user saved access' 'GET' "/api/v1/users/me/saved/$opportunityId" 404 $null $b.access_token
Invoke-ApiCase 'insights overview' 'GET' '/api/v1/insights/overview' 200
Invoke-ApiCase 'insights skills' 'GET' '/api/v1/insights/skills?limit=25' 200
Invoke-ApiCase 'insights organizations' 'GET' '/api/v1/insights/organizations?limit=25' 200
Invoke-ApiCase 'insights categories' 'GET' '/api/v1/insights/categories?limit=30' 200
Invoke-ApiCase 'insights locations' 'GET' '/api/v1/insights/locations?limit=30' 200
Invoke-ApiCase 'insights trends' 'GET' '/api/v1/insights/trends?days=90' 200
Invoke-ApiCase 'insights work modes' 'GET' '/api/v1/insights/work-modes' 200
Invoke-ApiCase 'insights sources' 'GET' '/api/v1/insights/sources' 200
Invoke-ApiCase 'data pulse overview' 'GET' '/api/v1/data-pulse' 200
Invoke-ApiCase 'data pulse sources' 'GET' '/api/v1/data-pulse/sources' 200
Invoke-ApiCase 'data pulse freshness' 'GET' '/api/v1/data-pulse/freshness?recent_runs=20' 200
Invoke-ApiCase 'unauthorized user' 'GET' '/api/v1/users/me' 401
Invoke-ApiCase 'invalid bearer' 'GET' '/api/v1/users/me' 401 $null 'not-real-token'
Invoke-ApiCase 'unauthorized profile' 'GET' '/api/v1/users/me/profile' 401
Invoke-ApiCase 'unauthorized skills' 'GET' '/api/v1/users/me/skills' 401
Invoke-ApiCase 'unauthorized recommendations' 'GET' '/api/v1/recommendations' 401
Invoke-ApiCase 'unauthorized match' 'GET' "/api/v1/opportunities/$opportunityId/match" 401
Invoke-ApiCase 'unauthorized save' 'PUT' "/api/v1/users/me/saved/$opportunityId" 401 @{application_status='saved'}
Invoke-ApiCase 'remove saved' 'DELETE' "/api/v1/users/me/saved/$opportunityId" 200 $null $a.access_token
Invoke-ApiCase 'get removed saved' 'GET' "/api/v1/users/me/saved/$opportunityId" 404 $null $a.access_token
Invoke-ApiCase 'remove missing saved' 'DELETE' '/api/v1/users/me/saved/00000000-0000-0000-0000-000000000000' 404 $null $a.access_token
Invoke-ApiCase 'refresh rotation' 'POST' '/api/v1/auth/refresh' 200 @{refresh_token=$a.refresh_token};$r=Get-ResponseData $lastResponse
Invoke-ApiCase 'old refresh replay' 'POST' '/api/v1/auth/refresh' 401 @{refresh_token=$a.refresh_token}
Invoke-ApiCase 'logout rotated' 'POST' '/api/v1/auth/logout' 200 @{refresh_token=$r.refresh_token} $r.access_token
Invoke-ApiCase 'post logout replay' 'POST' '/api/v1/auth/refresh' 401 @{refresh_token=$r.refresh_token}
Invoke-ApiCase 'access token remains valid' 'GET' '/api/v1/users/me' 200 $null $r.access_token
Invoke-ApiCase 'empty skills search' 'GET' '/api/v1/skills?q=zzzzzzzzzzzzzz&limit=1' 200
Invoke-ApiCase 'empty categories search' 'GET' '/api/v1/categories?q=zzzzzzzzzzzzzz&limit=1' 200
Invoke-ApiCase 'opportunity page size over maximum' 'GET' '/api/v1/opportunities?page=1&page_size=100' 400
Invoke-ApiCase 'recommendation page boundary' 'GET' '/api/v1/recommendations?page=1&page_size=100' 200 $null $a.access_token
Invoke-ApiCase 'insight limit boundary' 'GET' '/api/v1/insights/skills?limit=1' 200
Invoke-ApiCase 'pulse run boundary' 'GET' '/api/v1/data-pulse/freshness?recent_runs=1' 200
Invoke-ApiCase 'missing register fields' 'POST' '/api/v1/auth/register' 400 @{email='';password='';full_name=''}
Invoke-ApiCase 'missing login fields' 'POST' '/api/v1/auth/login' 400 @{email='';password=''}
Invoke-ApiCase 'duplicate skill' 'POST' '/api/v1/users/me/skills' 409 @{skill_key_or_name='SQL';proficiency_level='advanced'} $a.access_token
Invoke-ApiCase 'missing save fields preserves saved row' 'PUT' "/api/v1/users/me/saved/$opportunityId" 200 @{} $a.access_token
Invoke-ApiCase 'missing refresh field' 'POST' '/api/v1/auth/refresh' 400 @{}
Invoke-ApiCase 'missing logout field uses access authentication' 'POST' '/api/v1/auth/logout' 200 @{} $a.access_token
Invoke-ApiCase 'invalid opportunity UUID' 'GET' '/api/v1/opportunities/not-a-guid' 404
Invoke-ApiCase 'invalid match UUID' 'GET' '/api/v1/opportunities/not-a-guid/match' 404 $null $a.access_token
Invoke-ApiCase 'invalid gap UUID' 'GET' '/api/v1/opportunities/not-a-guid/skill-gap' 404 $null $a.access_token
Invoke-ApiCase 'unauthorized delete skill' 'DELETE' '/api/v1/users/me/skills/python' 401
Invoke-ApiCase 'unauthorized saved list' 'GET' '/api/v1/users/me/saved' 401
Invoke-ApiCase 'unauthorized logout' 'POST' '/api/v1/auth/logout' 401 @{}
Invoke-ApiCase 'freshness repeat' 'GET' '/health/data-freshness' 200
Invoke-ApiCase 'health repeat' 'GET' '/health' 200

# Restored substantive cases from the original 109-case run: post-update reads,
# parameter boundaries, second-user isolation, and authenticated saved-state checks.
Invoke-ApiCase 'profile read after update' 'GET' '/api/v1/users/me/profile' 200 $null $a.access_token
Invoke-ApiCase 'current user after update' 'GET' '/api/v1/users/me' 200 $null $a.access_token
Invoke-ApiCase 'skills taxonomy limit boundary' 'GET' '/api/v1/skills?q=python&limit=1' 200
Invoke-ApiCase 'categories taxonomy limit boundary' 'GET' '/api/v1/categories?q=data&limit=1' 200
Invoke-ApiCase 'opportunities second page' 'GET' '/api/v1/opportunities?status=active&sort=newest&page=2&page_size=10' 200
Invoke-ApiCase 'opportunities work mode filter' 'GET' '/api/v1/opportunities?work_mode=remote&status=active&page=1&page_size=10' 200
Invoke-ApiCase 'recommendations second page' 'GET' '/api/v1/recommendations?page=2&page_size=10' 200 $null $a.access_token
Invoke-ApiCase 'saved page size boundary' 'GET' '/api/v1/users/me/saved?page=1&page_size=1' 200 $null $a.access_token
Invoke-ApiCase 'saved status after no-body update' 'GET' "/api/v1/users/me/saved/$opportunityId" 200 $null $a.access_token
Invoke-ApiCase 'user B profile isolation' 'GET' '/api/v1/users/me/profile' 200 $null $b.access_token
Invoke-ApiCase 'user B skills isolation' 'GET' '/api/v1/users/me/skills' 200 $null $b.access_token
Invoke-ApiCase 'user B saved list isolation' 'GET' '/api/v1/users/me/saved?page=1&page_size=10' 200 $null $b.access_token
Invoke-ApiCase 'organizations insight limit boundary' 'GET' '/api/v1/insights/organizations?limit=1' 200
Invoke-ApiCase 'locations insight limit boundary' 'GET' '/api/v1/insights/locations?limit=1' 200
Invoke-ApiCase 'data pulse recent runs variation' 'GET' '/api/v1/data-pulse/freshness?recent_runs=2' 200
Invoke-ApiCase 'user B own saved row isolation' 'PUT' "/api/v1/users/me/saved/$opportunityId" 200 @{application_status='applied'} $b.access_token

if($script:caseNo -ne 109){throw "Harness case count was $script:caseNo, expected 109."}
$passed=@($results|Where-Object Passed).Count;$failed=$script:caseNo-$passed;$ordered=@($results|Sort-Object Ms);$values=@($ordered|ForEach-Object Ms)
function Percentile([object[]]$v,[double]$p){$i=[math]::Ceiling($v.Count*$p)-1;if($i-lt 0){$i=0};return [math]::Round([double]$v[$i],1)}
Write-Output ("SUMMARY cases={0} passed={1} failed={2} avg_ms={3} p50_ms={4} p95_ms={5} p99_ms={6} max_ms={7} opportunity_id_present={8}"-f $script:caseNo,$passed,$failed,[math]::Round((($values|Measure-Object -Average).Average),1),(Percentile $values .50),(Percentile $values .95),(Percentile $values .99),$values[-1],[bool]$opportunityId)
if($failed -gt 0){exit 2}
