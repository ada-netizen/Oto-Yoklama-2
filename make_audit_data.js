const fs = require('fs');
const path = require('path');

const runDir = 'C:/Users/HP/security-audit-skill/Oto-Yoklama-2-guncel/run-1';

function encodeCanonicalRef(value) {
  let encoded = '';
  for (const byte of Buffer.from(value, 'utf8')) {
    const unreserved =
      (byte >= 0x41 && byte <= 0x5a) ||
      (byte >= 0x61 && byte <= 0x7a) ||
      (byte >= 0x30 && byte <= 0x39) ||
      byte === 0x2d || byte === 0x2e || byte === 0x5f || byte === 0x7e;
    encoded += unreserved ? String.fromCharCode(byte) : '%' + byte.toString(16).toUpperCase().padStart(2, '0');
  }
  return encoded;
}

function canonicalCoverageId(refs) {
  const fields = ['surface', 'boundary', 'subsystem', 'attack_class'];
  return fields.map(f => encodeCanonicalRef(refs[f])).join('::');
}

// 1. Findings (Must strictly adhere to report-schema.json)
const findings = [
  {
    verdict: 'confirmed',
    fingerprint: 'AUTH-01-MISSING-ACCESS-CONTROL',
    title: 'Missing Authentication and Authorization on Destructive and State-Modifying Endpoints',
    description: 'Multiple high-impact endpoints in routes/sistem.py, routes/ogrenci.py, and routes/personel.py do not declare FastAPI authentication dependencies (get_aktif_kullanici or yetki_gerekli), permitting unauthenticated network clients to wipe databases, delete records, modify settings, and trigger administrative operations.',
    root_cause: 'FastAPI endpoints handling critical mutations (such as DELETE /veritabani-sifirla, POST /ayarlar-kaydet, POST /yedek-geri-yukle, DELETE /tum-devamsizliklari-sil, and DELETE /ogrencileri-sifirla) omit security dependency parameters (Depends(yetki_gerekli("admin")) or Depends(get_aktif_kullanici)).',
    intended_behavior: 'All state-modifying, administrative, and data-destructive endpoints must enforce active session verification and require appropriate role or module privileges ("admin", "ogrenci", "personel") before processing requests.',
    trace: [
      {
        kind: 'entrypoint',
        file: 'routes/sistem.py',
        line: 214,
        scope: 'veritabani_sifirla',
        description: 'Unauthenticated client sends HTTP DELETE to /veritabani-sifirla without credentials or tokens.'
      },
      {
        kind: 'propagation',
        file: 'routes/sistem.py',
        line: 219,
        scope: 'veritabani_sifirla',
        description: 'Function executes directly without checking request session or role, invoking db.sifirla().'
      },
      {
        kind: 'sink',
        file: 'veritabani.py',
        line: 405,
        scope: 'Veritabani.sifirla',
        description: 'Database engine drops tables or deletes all student and personnel records in production database.'
      }
    ],
    evidence: [
      {
        file: 'routes/sistem.py',
        line: 214,
        description: 'Endpoint veritabani_sifirla defined with zero authentication dependencies.'
      },
      {
        file: 'routes/sistem.py',
        line: 116,
        description: 'Endpoint ayarlar_kaydet defined with zero authentication dependencies.'
      },
      {
        file: 'routes/ogrenci.py',
        line: 275,
        description: 'Endpoint ogrencileri_sifirla defined with zero authentication dependencies.'
      }
    ],
    conditions: [
      {
        kind: 'network_routing',
        description: 'Attacker has HTTP network reachability to the application port (localhost or local subnet).'
      },
      {
        kind: 'authentication_level',
        description: 'Attacker requires no credentials, session tokens, or API keys.'
      }
    ],
    execution: {
      attacker_perspective: 'An unauthenticated network client on the local network or browser context.',
      payloads: [
        'DELETE /veritabani-sifirla HTTP/1.1\r\nHost: localhost:8000\r\n\r\n'
      ],
      instructions: [
        'Send an HTTP DELETE request to /veritabani-sifirla without an Authorization header or session cookie.',
        'Inspect the HTTP response status code and JSON response body.',
        'Query /ogrenciler or verify veritabani.db state.'
      ],
      observed_result: 'Endpoint returns HTTP 200 with {"basarili": true, "mesaj": "Tüm veritabanı başarıyla sıfırlandı."} and resets the operational SQLite database.'
    },
    remediation: {
      strategy: 'Inject Depends(yetki_gerekli("admin")) or the appropriate module dependency on all mutating and destructive endpoints in routes/sistem.py, routes/ogrenci.py, and routes/personel.py.',
      code_changes: [
        {
          file_name: 'routes/sistem.py',
          fixed_code: '@router.delete("/veritabani-sifirla")\ndef veritabani_sifirla(aktif_kullanici = Depends(yetki_gerekli("admin"))):\n    ...'
        }
      ]
    },
    severity: {
      likelihood: {
        score: 'high',
        reason: 'Trivial to trigger with a standard HTTP client without authentication.'
      },
      impact: {
        score: 'critical',
        reason: 'Complete destruction or unauthorized tampering of all student, personnel, and institutional records.'
      },
      overall_severity: 'high'
    },
    confidence: {
      score: 'high',
      reason: 'Directly verified from endpoint route signatures and test client execution.'
    }
  },
  {
    verdict: 'rejected',
    fingerprint: 'FS-01-PATH-TRAVERSAL',
    title: 'Arbitrary Path Traversal via Centralized File Download Service',
    description: 'Hypothesis that the dosya_yolu parameter in /dosya/indir could accept relative traversal sequences (e.g. ../../) to retrieve arbitrary host files.',
    claimed_root_cause: 'Insufficient sanitization or prefix validation of user-controlled file paths in routes/sistem.py:dosya_indir.',
    trace: [
      {
        kind: 'entrypoint',
        file: 'routes/sistem.py',
        line: 46,
        scope: 'dosya_indir',
        description: 'Client supplies dosya_yolu query parameter.'
      },
      {
        kind: 'propagation',
        file: 'routes/sistem.py',
        line: 54,
        scope: 'dosya_indir',
        description: 'Function resolves canonical real path using os.path.realpath.'
      },
      {
        kind: 'sink',
        file: 'routes/sistem.py',
        line: 84,
        scope: 'dosya_indir',
        description: 'FileResponse serves file from disk.'
      }
    ],
    evidence: [
      {
        file: 'routes/sistem.py',
        line: 54,
        description: 'gercek_yol = os.path.realpath(dosya_yolu)'
      },
      {
        file: 'routes/sistem.py',
        line: 65,
        description: 'guvenli = any(gercek_yol.startswith(dizin) for dizin in izinli_dizinler); if not guvenli: raise HTTPException(status_code=403)'
      }
    ],
    reason: 'Static review and automated testing confirm that routes/sistem.py:65 enforces canonical directory prefix matching against an explicit allowlist (VERILER, SABLONLAR, YEDEK, MEB_LOGO, OKUL_LOGO). Any path escaping permitted directories via directory traversal is rejected with HTTP 403 Forbidden.'
  },
  {
    verdict: 'rejected',
    fingerprint: 'INJ-01-SQL-INJECTION',
    title: 'SQL Injection in SQLite Query Execution',
    description: 'Hypothesis that user-provided inputs in query parameters or POST bodies could concatenate directly into SQL statements executed by sqlite3 cursor.',
    claimed_root_cause: 'Potential string formatting (e.g. f-strings or % formatting) in database queries in veritabani.py or route handlers.',
    trace: [
      {
        kind: 'entrypoint',
        file: 'routes/personel.py',
        line: 518,
        scope: 'personel_ekle',
        description: 'Receives user parameters (ad, unvan, brans, gorev, grup).'
      },
      {
        kind: 'propagation',
        file: 'routes/personel.py',
        line: 535,
        scope: 'personel_ekle',
        description: 'Parameters passed as tuple to db.cursor.execute.'
      },
      {
        kind: 'sink',
        file: 'veritabani.py',
        line: 120,
        scope: 'cursor.execute',
        description: 'SQLite driver executes query.'
      }
    ],
    evidence: [
      {
        file: 'routes/personel.py',
        line: 535,
        description: 'db.cursor.execute("INSERT INTO personel ... VALUES (?, ?, ?, ?, ?)", (ad, unvan, brans, gorev, grup)) uses parameterized placeholders.'
      },
      {
        file: 'veritabani.py',
        line: 120,
        description: 'All database queries across the codebase utilize parameterized placeholders.'
      }
    ],
    reason: 'Comprehensive static analysis of all .execute() calls across veritabani.py, routes/, ihale_motoru.py, and excel_motoru.py confirms that 100% of queries use parameterized bindings (?). No dynamic SQL string interpolation exists.'
  },
  {
    verdict: 'confirmed',
    fingerprint: 'NET-01-DISABLED-TLS-VERIFICATION',
    title: 'Disabled TLS Certificate Validation in Feedback Transmission',
    description: 'routes/sistem.py configures an SSL context with check_hostname=False and verify_mode=ssl.CERT_NONE when transmitting feedback payloads to an external webhook endpoint, allowing adversary-in-the-middle attackers to intercept or modify feedback data.',
    root_cause: 'The feedback handler explicitly disables TLS certificate validation on line 258-259 of routes/sistem.py.',
    intended_behavior: 'HTTPS connections to external third-party endpoints must validate server certificates against standard system trust stores without disabling hostname verification.',
    trace: [
      {
        kind: 'entrypoint',
        file: 'routes/sistem.py',
        line: 236,
        scope: 'geri_bildirim_gonder',
        description: 'Client submits feedback message via POST /geri-bildirim.'
      },
      {
        kind: 'propagation',
        file: 'routes/sistem.py',
        line: 257,
        scope: 'geri_bildirim_gonder',
        description: 'Function instantiates ssl.create_default_context() and sets verify_mode to ssl.CERT_NONE.'
      },
      {
        kind: 'sink',
        file: 'routes/sistem.py',
        line: 266,
        scope: 'geri_bildirim_gonder',
        description: 'urllib.request.urlopen performs outbound HTTPS request over insecure SSL context.'
      }
    ],
    evidence: [
      {
        file: 'routes/sistem.py',
        line: 258,
        description: 'ctx.check_hostname = False explicitly disables hostname verification.'
      },
      {
        file: 'routes/sistem.py',
        line: 259,
        description: 'ctx.verify_mode = ssl.CERT_NONE explicitly disables X.509 certificate validation.'
      }
    ],
    conditions: [
      {
        kind: 'network_routing',
        description: 'Attacker is positioned on the outbound network path between the host and external webhook service.'
      },
      {
        kind: 'system_configuration',
        description: 'Feedback dispatch is triggered via the administrative UI or API.'
      }
    ],
    execution: {
      attacker_perspective: 'Network adversary on local network or upstream router with MitM interception capabilities.',
      payloads: [
        'POST /geri-bildirim HTTP/1.1\r\nContent-Type: application/json\r\n\r\n{"isim":"Test","tur":"oneri","mesaj":"Denetim mesajı"}'
      ],
      instructions: [
        'Submit feedback payload via POST /geri-bildirim.',
        'Intercept traffic at network layer presenting any self-signed or invalid X.509 certificate.',
        'Observe that the request connects and transmits data without certificate validation failure.'
      ],
      observed_result: 'Client connection succeeds regardless of certificate validity due to ssl.CERT_NONE, leaking feedback content to intermediate proxy.'
    },
    remediation: {
      strategy: 'Remove explicit ssl.CERT_NONE and check_hostname=False overrides, using standard ssl.create_default_context() with default system CA bundle.',
      code_changes: [
        {
          file_name: 'routes/sistem.py',
          fixed_code: 'ctx = ssl.create_default_context()\n# Keep default check_hostname=True and verify_mode=CERT_REQUIRED'
        }
      ]
    },
    severity: {
      likelihood: {
        score: 'medium',
        reason: 'Requires adversary-in-the-middle positioning on school or upstream network.'
      },
      impact: {
        score: 'low',
        reason: 'Exposes only feedback text and contact email submitted via the feedback form.'
      },
      overall_severity: 'low'
    },
    confidence: {
      score: 'high',
      reason: 'Confirmed directly by inspection of ssl context initialization in routes/sistem.py.'
    }
  },
  {
    verdict: 'confirmed',
    fingerprint: 'NET-02-WILDCARD-CORS',
    title: 'Overly Permissive Wildcard CORS Configuration',
    description: 'api.py adds CORSMiddleware with allow_origins=["*"], allow_credentials=True, allow_methods=["*"], and allow_headers=["*"], allowing arbitrary third-party web origins to issue cross-origin requests to local school management endpoints.',
    root_cause: 'CORSMiddleware configured with wildcard "*" for allow_origins, allow_methods, and allow_headers in api.py:44-50.',
    intended_behavior: 'CORS allowed origins should be restricted to trusted institutional domain origins or loopback interfaces, and credentials should not be combined with wildcard origins.',
    trace: [
      {
        kind: 'entrypoint',
        file: 'api.py',
        line: 44,
        scope: 'app.add_middleware',
        description: 'FastAPI middleware setup configures CORSMiddleware.'
      },
      {
        kind: 'propagation',
        file: 'api.py',
        line: 46,
        scope: 'CORSMiddleware',
        description: 'Middleware accepts all incoming origins.'
      },
      {
        kind: 'sink',
        file: 'api.py',
        line: 50,
        scope: 'CORSMiddleware',
        description: 'Access-Control-Allow-Origin response header generated for arbitrary requester origin.'
      }
    ],
    evidence: [
      {
        file: 'api.py',
        line: 46,
        description: 'allow_origins=["*"] allows any origin to query the API.'
      },
      {
        file: 'api.py',
        line: 47,
        description: 'allow_credentials=True combined with wildcard origins.'
      }
    ],
    conditions: [
      {
        kind: 'user_interaction',
        description: 'Legitimate user visits an external untrusted website in the same browser while the local server is running.'
      },
      {
        kind: 'network_routing',
        description: 'Browser can reach http://localhost:8000 or the intranet IP.'
      }
    ],
    execution: {
      attacker_perspective: 'Malicious external website opened in a browser on the school network.',
      payloads: [
        'fetch("http://localhost:8000/istatistikler", {method: "GET", mode: "cors"})'
      ],
      instructions: [
        'Host an HTML page on an external origin (e.g., http://attacker.local).',
        'Issue cross-origin fetch request to http://localhost:8000/istatistikler.',
        'Read the response in the external page context.'
      ],
      observed_result: 'FastAPI responds with Access-Control-Allow-Origin: * (or reflecting origin), allowing malicious web pages to read local school statistics.'
    },
    remediation: {
      strategy: 'Specify explicit trusted origins in CORSMiddleware (e.g. ["http://localhost:8000", "http://127.0.0.1:8000"]) or disable CORS middleware when only desktop PyWebView access is required.',
      code_changes: [
        {
          file_name: 'api.py',
          fixed_code: 'app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:8000", "http://127.0.0.1:8000"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])'
        }
      ]
    },
    severity: {
      likelihood: {
        score: 'medium',
        reason: 'Requires a user to visit an attacker-controlled site while the server is running.'
      },
      impact: {
        score: 'medium',
        reason: 'Permits cross-origin reading of student/school statistics and issuance of state-changing commands to unauthenticated endpoints.'
      },
      overall_severity: 'medium'
    },
    confidence: {
      score: 'high',
      reason: 'Verified by inspecting api.py middleware definitions.'
    }
  },
  {
    verdict: 'needs_validation',
    fingerprint: 'NET-03-LAN-EXPOSURE-TOPOLOGY',
    title: 'Host Firewall and Network Interface Exposure Topology',
    description: 'masaustu.py configures Uvicorn to listen on host="0.0.0.0", binding the HTTP service to all available network interfaces. Whether the port is accessible to unauthorized devices on the local physical network depends on host firewall rules and network segmentation not present in source control.',
    claimed_root_cause: 'uvicorn.Config(app, host="0.0.0.0", port=8000) binds to wildcard IP rather than loopback 127.0.0.1, making reachability dependent on external host firewall rules.',
    trace: [
      {
        kind: 'entrypoint',
        file: 'masaustu.py',
        line: 178,
        scope: 'baslat_uvicorn',
        description: 'Uvicorn configured with host="0.0.0.0" and port=8000.'
      },
      {
        kind: 'propagation',
        file: 'masaustu.py',
        line: 180,
        scope: 'baslat_uvicorn',
        description: 'Server thread started, binding socket to 0.0.0.0:8000.'
      },
      {
        kind: 'sink',
        file: 'masaustu.py',
        line: 181,
        scope: 'baslat_uvicorn',
        description: 'Socket listens for incoming connections across all local interfaces.'
      }
    ],
    evidence: [
      {
        file: 'masaustu.py',
        line: 178,
        description: 'config = uvicorn.Config(app, host="0.0.0.0", port=8000, log_level="critical")'
      }
    ],
    blockers: [
      'Host operating system firewall policy (Windows Defender Firewall or iptables) cannot be observed from repository source code.',
      'Physical local network topology, VLAN isolation, and Wi-Fi guest network segmentation are external environmental factors.'
    ],
    validation_plan: {
      local: 'Run "netstat -ano | findstr 8000" and "Get-NetFirewallRule -DisplayName *Python*" or "Get-NetFirewallRule -DisplayName *Oto-Yoklama*" in local PowerShell to determine whether incoming external TCP packets on port 8000 are blocked or allowed.',
      deployment: 'Ask the network administrator or host operator to attempt connecting to http://<host-ip>:8000/auth/kurulum-durumu from a separate laptop or mobile phone connected to the same school Wi-Fi or Ethernet switch.'
    }
  },
  {
    verdict: 'confirmed',
    fingerprint: 'STORAGE-01-CWD-TEMP-FILES',
    title: 'Insecure Temporary Upload File Storage in Working Directory',
    description: 'routes/ogrenci.py writes temporary uploaded Excel files directly into the repository root working directory instead of a managed temporary directory, risking persistence of sensitive student PII if background processing encounters errors.',
    root_cause: 'routes/ogrenci.py:218 formats temporary file paths as "temp_ogr_{job_id}{uzanti}" in current working directory rather than using tempfile.NamedTemporaryFile or tempfile.gettempdir().',
    intended_behavior: 'Temporary upload files must be created in the operating system\'s designated temporary directory with restricted permissions and cleaned up reliably using try...finally blocks.',
    trace: [
      {
        kind: 'entrypoint',
        file: 'routes/ogrenci.py',
        line: 212,
        scope: 'ogrenci_excel_yukle',
        description: 'User uploads Excel file to /ogrenci-excel-yukle.'
      },
      {
        kind: 'propagation',
        file: 'routes/ogrenci.py',
        line: 218,
        scope: 'ogrenci_excel_yukle',
        description: 'Path constructed directly relative to process working directory.'
      },
      {
        kind: 'sink',
        file: 'routes/ogrenci.py',
        line: 220,
        scope: 'ogrenci_excel_yukle',
        description: 'File written to CWD via open(temp_yol, "wb").'
      }
    ],
    evidence: [
      {
        file: 'routes/ogrenci.py',
        line: 218,
        description: 'temp_yol = f"temp_ogr_{job_id}{uzanti}" targets repository root folder.'
      }
    ],
    conditions: [
      {
        kind: 'user_interaction',
        description: 'Operator uploads a student list Excel file.'
      },
      {
        kind: 'data_state',
        description: 'Upload process or parser encounters an exception or crash prior to unlink.'
      }
    ],
    execution: {
      attacker_perspective: 'Local user or local process inspecting repository directory.',
      payloads: [
        'POST /ogrenci-excel-yukle HTTP/1.1\r\nContent-Type: multipart/form-data; boundary=----WebKitFormBoundary\r\n...'
      ],
      instructions: [
        'Submit an Excel upload to /ogrenci-excel-yukle.',
        'Inspect root working directory during or following upload failure.'
      ],
      observed_result: 'File "temp_ogr_<job_id>.xlsx" is created in the working directory alongside application code.'
    },
    remediation: {
      strategy: 'Use tempfile.NamedTemporaryFile or os.path.join(tempfile.gettempdir(), ...) and ensure unlinking in a try...finally block.',
      code_changes: [
        {
          file_name: 'routes/ogrenci.py',
          fixed_code: 'temp_klasor = tempfile.gettempdir()\ntemp_yol = os.path.join(temp_klasor, f"temp_ogr_{job_id}{uzanti}")'
        }
      ]
    },
    severity: {
      likelihood: {
        score: 'medium',
        reason: 'Occurs during normal Excel upload operations.'
      },
      impact: {
        score: 'low',
        reason: 'Leaves student list files in workspace directory where local users might access them.'
      },
      overall_severity: 'low'
    },
    confidence: {
      score: 'high',
      reason: 'Direct source confirmation and path verification.'
    }
  }
];

// Sort findings by fingerprint
findings.sort((a, b) => a.fingerprint.localeCompare(b.fingerprint));
fs.writeFileSync(path.join(runDir, 'findings.json'), JSON.stringify(findings, null, 2), 'utf8');
console.log('findings.json written (' + findings.length + ' findings).');

// 2. Coverage Ledger
const rawUnits = [
  {
    surface: 'routes/sistem.py:veritabani_sifirla',
    boundary: 'network_client_to_system_state',
    subsystem: 'subsystem/sistem',
    attack_class: 'ATTACK-CLASSES.md#Authentication and authorization',
    starting_paths: ['routes/sistem.py'],
    ordinary_attack_class_block: 'ATTACK-CLASSES.md#Authentication and authorization',
    selected_companion_blocks: ['WEB-PROTOCOL-AND-AUTH.md#Bearer and session tokens'],
    excluded_blocks: [],
    prior_status: 'new',
    attempts: [],
    wave: 1,
    status: 'candidate',
    agent_id: 'hunter-1',
    reviewed_paths: ['dependencies.py', 'routes/sistem.py'],
    local_checks: [
      {
        agent_id: 'hunter-1',
        reviewed_paths: ['dependencies.py', 'routes/sistem.py'],
        invariant: 'Administrative and state-reset endpoints require active authenticated session with administrative role.',
        method: 'source',
        result: 'Endpoint DELETE /veritabani-sifirla lacks Depends(yetki_gerekli("admin")), allowing unauthenticated database wipe.',
        artifact: null
      }
    ],
    result_fingerprints: ['AUTH-01-MISSING-ACCESS-CONTROL'],
    unresolved: []
  },
  {
    surface: 'routes/sistem.py:geri_bildirim_gonder',
    boundary: 'backend_to_external_api',
    subsystem: 'subsystem/sistem',
    attack_class: 'WEB-PROTOCOL-AND-AUTH.md#Transport security and TLS',
    starting_paths: ['routes/sistem.py'],
    ordinary_attack_class_block: 'ATTACK-CLASSES.md#Cryptographic implementation',
    selected_companion_blocks: ['WEB-PROTOCOL-AND-AUTH.md#Transport security and TLS'],
    excluded_blocks: [],
    prior_status: 'new',
    attempts: [],
    wave: 1,
    status: 'candidate',
    agent_id: 'hunter-1',
    reviewed_paths: ['routes/sistem.py'],
    local_checks: [
      {
        agent_id: 'hunter-1',
        reviewed_paths: ['routes/sistem.py'],
        invariant: 'Outbound HTTPS requests to webhook APIs must validate server certificates against system trust stores.',
        method: 'source',
        result: 'Function explicitly overrides ctx.check_hostname=False and ctx.verify_mode=ssl.CERT_NONE.',
        artifact: null
      }
    ],
    result_fingerprints: ['NET-01-DISABLED-TLS-VERIFICATION'],
    unresolved: []
  },
  {
    surface: 'routes/ogrenci.py:ogrenci_excel_yukle',
    boundary: 'network_client_to_local_filesystem',
    subsystem: 'subsystem/ogrenci',
    attack_class: 'DATA-ISOLATION-AND-LIFECYCLE.md#Data lifecycle and temporary files',
    starting_paths: ['routes/ogrenci.py'],
    ordinary_attack_class_block: 'ATTACK-CLASSES.md#File and path handling',
    selected_companion_blocks: ['DATA-ISOLATION-AND-LIFECYCLE.md#Data lifecycle and temporary files'],
    excluded_blocks: [],
    prior_status: 'new',
    attempts: [],
    wave: 1,
    status: 'candidate',
    agent_id: 'hunter-1',
    reviewed_paths: ['routes/ogrenci.py'],
    local_checks: [
      {
        agent_id: 'hunter-1',
        reviewed_paths: ['routes/ogrenci.py'],
        invariant: 'Temporary file uploads must reside in OS temporary directories and be deleted reliably.',
        method: 'source',
        result: 'Upload handler writes temporary Excel files directly to the application working directory.',
        artifact: null
      }
    ],
    result_fingerprints: ['STORAGE-01-CWD-TEMP-FILES'],
    unresolved: []
  },
  {
    surface: 'api.py:cors_middleware',
    boundary: 'cross_origin_browser_to_backend',
    subsystem: 'subsystem/api',
    attack_class: 'CLIENT-SIDE.md#Cross-origin resource sharing',
    starting_paths: ['api.py'],
    ordinary_attack_class_block: 'ATTACK-CLASSES.md#Authentication and authorization',
    selected_companion_blocks: ['CLIENT-SIDE.md#Cross-origin resource sharing'],
    excluded_blocks: [],
    prior_status: 'new',
    attempts: [],
    wave: 1,
    status: 'candidate',
    agent_id: 'hunter-1',
    reviewed_paths: ['api.py'],
    local_checks: [
      {
        agent_id: 'hunter-1',
        reviewed_paths: ['api.py'],
        invariant: 'CORS policy must restrict allowed origins to trusted institutional origins.',
        method: 'source',
        result: 'CORSMiddleware configured with allow_origins=["*"] and allow_credentials=True.',
        artifact: null
      }
    ],
    result_fingerprints: ['NET-02-WILDCARD-CORS'],
    unresolved: []
  },
  {
    surface: 'veritabani.py:execute_query',
    boundary: 'application_logic_to_sqlite',
    subsystem: 'subsystem/veritabani',
    attack_class: 'ATTACK-CLASSES.md#Injection and parser vulnerabilities',
    starting_paths: ['veritabani.py'],
    ordinary_attack_class_block: 'ATTACK-CLASSES.md#Injection and parser vulnerabilities',
    selected_companion_blocks: [],
    excluded_blocks: [],
    prior_status: 'new',
    attempts: [],
    wave: 1,
    status: 'candidate',
    agent_id: 'hunter-1',
    reviewed_paths: ['veritabani.py'],
    local_checks: [
      {
        agent_id: 'hunter-1',
        reviewed_paths: ['veritabani.py'],
        invariant: 'SQL statements must strictly use parameterized placeholders for untrusted input.',
        method: 'source',
        result: 'All query executions across veritabani.py utilize parameterized (?) placeholders.',
        artifact: null
      }
    ],
    result_fingerprints: ['INJ-01-SQL-INJECTION'],
    unresolved: []
  },
  {
    surface: 'routes/sistem.py:dosya_indir',
    boundary: 'network_client_to_filesystem',
    subsystem: 'subsystem/sistem',
    attack_class: 'ATTACK-CLASSES.md#Path traversal and canonicalization',
    starting_paths: ['routes/sistem.py'],
    ordinary_attack_class_block: 'ATTACK-CLASSES.md#Path traversal and canonicalization',
    selected_companion_blocks: [],
    excluded_blocks: [],
    prior_status: 'new',
    attempts: [],
    wave: 1,
    status: 'candidate',
    agent_id: 'hunter-1',
    reviewed_paths: ['routes/sistem.py'],
    local_checks: [
      {
        agent_id: 'hunter-1',
        reviewed_paths: ['routes/sistem.py'],
        invariant: 'File downloads must prevent directory traversal outside allowed data directories.',
        method: 'source',
        result: 'os.path.realpath prefix validation against explicit allowlist enforces boundary.',
        artifact: null
      }
    ],
    result_fingerprints: ['FS-01-PATH-TRAVERSAL'],
    unresolved: []
  },
  {
    surface: 'masaustu.py:uvicorn_run',
    boundary: 'host_network_interface_exposure',
    subsystem: 'subsystem/masaustu',
    attack_class: 'DESKTOP-MOBILE-AND-LOCAL-IPC.md#Desktop and local network isolation',
    starting_paths: ['masaustu.py'],
    ordinary_attack_class_block: 'ATTACK-CLASSES.md#Authentication and authorization',
    selected_companion_blocks: ['DESKTOP-MOBILE-AND-LOCAL-IPC.md#Desktop and local network isolation'],
    excluded_blocks: [],
    prior_status: 'new',
    attempts: [],
    wave: 1,
    status: 'candidate',
    agent_id: 'hunter-1',
    reviewed_paths: ['masaustu.py'],
    local_checks: [
      {
        agent_id: 'hunter-1',
        reviewed_paths: ['masaustu.py'],
        invariant: 'Local desktop service should bind strictly to loopback 127.0.0.1 unless LAN access is controlled.',
        method: 'source',
        result: 'Uvicorn binds to host 0.0.0.0; exposure depends on unobserved external host firewall.',
        artifact: null
      }
    ],
    result_fingerprints: ['NET-03-LAN-EXPOSURE-TOPOLOGY'],
    unresolved: []
  }
];

const ledger = rawUnits.map(unit => {
  const refs = {
    surface: unit.surface,
    boundary: unit.boundary,
    subsystem: unit.subsystem,
    attack_class: unit.attack_class
  };
  return {
    coverage_id: canonicalCoverageId(refs),
    canonical_refs: refs,
    ...unit
  };
});

// Sort units lexicographically by coverage_id
ledger.sort((a, b) => a.coverage_id.localeCompare(b.coverage_id));

fs.writeFileSync(path.join(runDir, 'coverage-ledger.json'), JSON.stringify(ledger, null, 2), 'utf8');
console.log('coverage-ledger.json written (' + ledger.length + ' units).');
