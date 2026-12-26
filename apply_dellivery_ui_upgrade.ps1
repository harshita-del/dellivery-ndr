$ErrorActionPreference = 'Stop'

$appPath = Join-Path (Get-Location).Path 'frontend/src/App.tsx'
$cssPath = Join-Path (Get-Location).Path 'frontend/src/App.css'

if (-not (Test-Path $appPath)) { throw "Could not find $appPath. Run this script from the dellivery-ndr project root." }
if (-not (Test-Path $cssPath)) { throw "Could not find $cssPath. Run this script from the dellivery-ndr project root." }

$app = [System.IO.File]::ReadAllText($appPath)
$css = [System.IO.File]::ReadAllText($cssPath)
$newline = if ($app.Contains("`r`n")) { "`r`n" } else { "`n" }
$app = $app.Replace("`r`n", "`n")
$cssNewline = if ($css.Contains("`r`n")) { "`r`n" } else { "`n" }
$css = $css.Replace("`r`n", "`n")

function Replace-ExactlyOnce {
    param(
        [string]$Text,
        [string]$Old,
        [string]$New,
        [string]$Description
    )
    $count = ([regex]::Matches($Text, [regex]::Escape($Old))).Count
    if ($count -ne 1) {
        throw "Expected exactly one match for '$Description', found $count. No files have been written."
    }
    return $Text.Replace($Old, $New)
}

if ($app.Contains('className="quick-actions"') -or $css.Contains('/* Customer chat interactions */')) {
    throw 'The Dellivery interaction upgrade appears to be already applied. No files have been written.'
}

$oldDemo = @(
'                </form>',
'',
'                <div className="privacy-note">'
) -join "`n"
$newDemo = @(
'                </form>',
'',
'                <button',
'                  type="button"',
'                  className="demo-shipment-button"',
'                  onClick={() => setAwb(''DLV0E65100001'')}',
'                >',
'                  Use demo shipment <span>DLV0E65100001</span>',
'                </button>',
'',
'                <div className="privacy-note">'
) -join "`n"
$app = Replace-ExactlyOnce $app $oldDemo $newDemo 'demo shipment shortcut'

$oldQuickActions = @(
'                    ))}',
'',
'                    {loading && ('
) -join "`n"
$newQuickActions = @(
'                    ))}',
'',
'                    {messages.length === 1 && !loading && (',
'                      <div className="quick-actions">',
'                        <div className="quick-actions-label">QUICK ACTIONS</div>',
'                        <div className="quick-actions-grid">',
'                          <button',
'                            type="button"',
'                            className="quick-action-button"',
'                            onClick={() => void sendMessage(''I want to reschedule my delivery'')}',
'                          >',
'                            <Clock size={16} />',
'                            <span>Reschedule delivery</span>',
'                            <ArrowRight size={14} />',
'                          </button>',
'                          <button',
'                            type="button"',
'                            className="quick-action-button"',
'                            onClick={() => void sendMessage(''I need to update my delivery address'')}',
'                          >',
'                            <MapPin size={16} />',
'                            <span>Update address</span>',
'                            <ArrowRight size={14} />',
'                          </button>',
'                          <button',
'                            type="button"',
'                            className="quick-action-button"',
'                            onClick={() => void sendMessage(''I want to convert my payment to prepaid'')}',
'                          >',
'                            <ShieldCheck size={16} />',
'                            <span>Prepaid payment</span>',
'                            <ArrowRight size={14} />',
'                          </button>',
'                          <button',
'                            type="button"',
'                            className="quick-action-button"',
'                            onClick={() => void sendMessage(''I want to speak to customer support'')}',
'                          >',
'                            <MessageCircle size={16} />',
'                            <span>Talk to support</span>',
'                            <ArrowRight size={14} />',
'                          </button>',
'                        </div>',
'                      </div>',
'                    )}',
'',
'                    {loading && ('
) -join "`n"
$app = Replace-ExactlyOnce $app $oldQuickActions $newQuickActions 'chat quick actions'

$oldConfirmation = @(
'                  {needsConfirmation && !loading && (',
'                    <div className="confirmation-panel">',
'                      <div className="confirmation-title">',
'                        <Clock size={17} /> Confirmation required',
'                      </div>',
'                      <p>Please confirm the proposed delivery action to proceed.</p>',
'                      <button',
'                        className="confirm-button"',
'                        onClick={() => void sendMessage(''Yes, confirm'')}',
'                      >',
'                        Yes, confirm reattempt <ArrowRight size={16} />',
'                      </button>',
'                    </div>',
'                  )}'
) -join "`n"
$newConfirmation = @(
'                  {needsConfirmation && !loading && (',
'                    <div className="confirmation-panel">',
'                      <div className="confirmation-title">',
'                        <ShieldCheck size={17} /> Review this action',
'                      </div>',
'                      <p>Confirm to continue, or decline to leave the request unchanged.</p>',
'                      <div className="confirmation-actions">',
'                        <button',
'                          type="button"',
'                          className="confirm-button"',
'                          onClick={() => void sendMessage(''Yes, confirm'')}',
'                        >',
'                          Confirm request <ArrowRight size={16} />',
'                        </button>',
'                        <button',
'                          type="button"',
'                          className="decline-button"',
'                          onClick={() => void sendMessage(''No'')}',
'                        >',
'                          No, cancel',
'                        </button>',
'                      </div>',
'                    </div>',
'                  )}'
) -join "`n"
$app = Replace-ExactlyOnce $app $oldConfirmation $newConfirmation 'generic confirm and decline controls'

$oldOnline = '<span className="online-indicator">â— Online</span>'
$newOnline = '<span className="online-indicator">&#8226; Online</span>'
if ($app.Contains($oldOnline)) { $app = $app.Replace($oldOnline, $newOnline) }

$oldDashFallback = "{item.customer_name || 'â€”'}"
$newDashFallback = "{item.customer_name || '\u2014'}"
if ($app.Contains($oldDashFallback)) { $app = $app.Replace($oldDashFallback, $newDashFallback) }

$oldFooter = '<span>DELLIVERY Â© 2026</span>'
$newFooter = '<span>DELLIVERY &#169; 2026</span>'
if ($app.Contains($oldFooter)) { $app = $app.Replace($oldFooter, $newFooter) }

$cssAdditions = @'

/* Customer chat interactions */
.demo-shipment-button {
  width: 100%;
  margin-top: 14px;
  padding: 10px 12px;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 7px;
  border: 1px dashed #cbded1;
  border-radius: 10px;
  background: #f8fbf8;
  color: #456653;
  font-size: 11px;
  font-weight: 650;
  transition: background .18s ease, border-color .18s ease;
}

.demo-shipment-button span {
  color: #16804f;
  font-variant-numeric: tabular-nums;
  font-weight: 800;
}

.demo-shipment-button:hover {
  background: #edf7f0;
  border-color: #8bb99a;
}

.quick-actions {
  width: 100%;
  padding: 2px 0 3px 35px;
}

.quick-actions-label {
  margin: 0 0 9px;
  color: #8a9890;
  font-size: 9px;
  font-weight: 800;
  letter-spacing: 1.25px;
}

.quick-actions-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 8px;
}

.quick-action-button {
  min-width: 0;
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 11px 10px;
  border: 1px solid #e3ece5;
  border-radius: 10px;
  background: #fff;
  color: #355544;
  text-align: left;
  font-size: 10px;
  font-weight: 700;
  transition: border-color .18s ease, background .18s ease, transform .18s ease;
}

.quick-action-button span {
  min-width: 0;
  flex: 1;
}

.quick-action-button svg:first-child {
  flex-shrink: 0;
  color: #16804f;
}

.quick-action-button svg:last-child {
  flex-shrink: 0;
  color: #9aaa9f;
}

.quick-action-button:hover {
  transform: translateY(-1px);
  border-color: #a8cdb4;
  background: #f6fbf7;
}

.quick-action-button:focus-visible,
.demo-shipment-button:focus-visible,
.decline-button:focus-visible {
  outline: 3px solid rgba(22, 128, 79, .2);
  outline-offset: 2px;
}

.confirmation-actions {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  gap: 9px;
}

.decline-button {
  padding: 10px 14px;
  border: 1px solid #e4e9e5;
  border-radius: 9px;
  background: #fff;
  color: #65736a;
  font-size: 11px;
  font-weight: 700;
  transition: background .18s ease, border-color .18s ease;
}

.decline-button:hover {
  border-color: #d7dfd9;
  background: #f7f9f7;
}

/* Keep the operations experience consistent with Dellivery's green identity. */
.nav-tab.active {
  background: #e8f5ed;
  border-color: #d0e8d8;
  color: #17633f;
}

.ops-heading h1 span {
  color: #16804f;
}

.ops-metric-icon {
  background: #e8f5ed;
  color: #16804f;
}

@media (max-width: 650px) {
  .quick-actions {
    padding-left: 0;
  }

  .quick-actions-grid {
    grid-template-columns: 1fr;
  }

  .confirmation-actions {
    grid-template-columns: 1fr;
  }
}
'@

if ($css.Contains('/* Customer chat interactions */')) {
    throw 'The App.css interaction styles already exist. No files have been written.'
}
$css = $css.TrimEnd() + "`n" + $cssAdditions + "`n"

# Write backups before touching either file.
$backupSuffix = '.before-ui-upgrade.bak'
Copy-Item $appPath ($appPath + $backupSuffix) -ErrorAction Stop
Copy-Item $cssPath ($cssPath + $backupSuffix) -ErrorAction Stop
$encoding = New-Object System.Text.UTF8Encoding($false)
[System.IO.File]::WriteAllText($appPath, $app.Replace("`n", $newline), $encoding)
[System.IO.File]::WriteAllText($cssPath, $css.Replace("`n", $cssNewline), $encoding)

Write-Host 'Dellivery frontend interaction upgrade applied.' -ForegroundColor Green
Write-Host 'Created backups:'
Write-Host "  $appPath$backupSuffix"
Write-Host "  $cssPath$backupSuffix"
Write-Host 'Next: run npm run build from the frontend directory.'
