let meta = #{
    name: "persona-brainstorm",
    description: "Brainstorm a clinic topic with the Südhang personas, one lane per method, then check the method contract",
    when_to_use: "Brainstorm a Speakr or clinic topic with the synthetic personas and a named method. Pass args.topic. args.method is optional.",
    phases: [
        #{ title: "Methods", detail: "one lane per brainstorming method" },
        #{ title: "Check", detail: "one checker per method lane" },
        #{ title: "Merge", detail: "one owner note" },
    ],
};

let idea_schema = #{
    "type": "object",
    "required": ["method", "personas", "brief"],
    "properties": #{
        "method": #{ "type": "string" },
        "personas": #{ "type": "array", "maxItems": 8, "items": #{ "type": "string" } },
        "brief": #{ "type": "string" },
    },
};
let check_schema = #{
    "type": "object",
    "required": ["ok", "reason"],
    "properties": #{
        "ok": #{ "type": "boolean" },
        "reason": #{ "type": "string" },
    },
};

if args == () {
    pause("verification", "Pass args.topic — the clinic question to brainstorm.");
}
let topic = args.topic;
if topic == () || topic == "" {
    pause("verification", "Pass args.topic — the clinic question to brainstorm.");
}
let method_arg = args.method;
let catalog = ["klassisch", "635", "scamper", "huete", "umkehr", "hmw"];
let chosen = [];
if method_arg == () || method_arg == "" {
    for name in catalog {
        chosen.push(name);
    }
} else {
    let known = false;
    for name in catalog {
        if name == method_arg {
            known = true;
        }
    }
    if !known {
        pause("verification", "Unknown args.method. Use klassisch, 635, scamper, huete, umkehr, or hmw.");
    }
    chosen.push(method_arg);
}

phase("Methods");
log(chosen.len().to_string() + " method lanes");
let jobs = [];
for name in chosen {
    let prompt = "Prepare a synthetic Klinik Suedhang persona brainstorm. Read files only. Do not call an API and do not edit files. ";
    prompt += "Read /nvmetank1/projects/speakr/scripts/persona_panel/methods.py. ";
    prompt += "List persona ids from /nvmetank1/projects/personas/populations/klinik-suedhang (**/*.agent.json) with read-only tools. ";
    prompt += "Topic: " + topic + ". Method: " + name + ". ";
    prompt += "For method 635 pick at most 6 persona ids. Otherwise pick at most 8. ";
    prompt += "The brief is the German instruction that this method gives each persona, taken from persona_task in that file. ";
    prompt += "Return method, personas, and brief. An empty personas list is invalid.";
    jobs.push(#{
        prompt: prompt,
        label: "method:" + name,
        capability_mode: "read-only",
        output_schema: idea_schema,
    });
}
let results = parallel(jobs);

let ideas = [];
let index = 0;
for item in results {
    if item != () && item.success && type_of(item.output) == "map" {
        try {
            if item.output.method != () && item.output.method != "" {
                ideas.push(item.output);
            } else {
                log("dropped method lane " + chosen[index]);
            }
        } catch (err) {
            log("dropped method lane " + chosen[index]);
        }
    } else {
        log("dropped method lane " + chosen[index]);
    }
    index += 1;
}
if ideas.len() == 0 {
    complete(#{ summary: "No method lane returned a brief.", ideas: [] });
}

phase("Check");
let checks = [];
for idea in ideas {
    let prompt = "Check this brainstorm brief against /nvmetank1/projects/speakr/scripts/persona_panel/methods.py. Read that file. ";
    prompt += "Method " + idea.method + " must match its task. ";
    prompt += "635 uses at most 6 personas and asks for exactly 3 ideas. ";
    prompt += "Set ok=true only when the brief text matches that method. Otherwise ok=false. ";
    prompt += "Topic: " + topic + ". Brief: " + idea.brief;
    checks.push(#{
        prompt: prompt,
        label: "check:" + idea.method,
        capability_mode: "read-only",
        output_schema: check_schema,
    });
}
let verdicts = parallel(checks);

let kept = [];
let cursor = 0;
for verdict in verdicts {
    let accepted = false;
    if verdict != () && verdict.success && type_of(verdict.output) == "map" {
        try {
            if verdict.output.ok == true {
                accepted = true;
            }
        } catch (err) {
            accepted = false;
        }
    }
    if accepted {
        kept.push(ideas[cursor]);
    } else {
        log("unchecked " + ideas[cursor].method);
    }
    cursor += 1;
}

phase("Merge");
let body = "Topic: " + topic + "\n";
for idea in kept {
    body += idea.method + ": " + idea.brief + "\n";
}
let merger = agent(
    "Write a short German note for the product owner. These are synthetic persona suggestions, not decisions. Use only the briefs below. Do not invent clinic facts.\n" + body,
    #{ label: "merge", capability_mode: "read-only" }
);
let report = "";
if merger != () && merger.success && type_of(merger.output) == "string" {
    report = merger.output;
}
let path = write_scratch_file("report.md", report);
complete(#{
    summary: kept.len().to_string() + " methods checked",
    path: path,
    report: report,
});
