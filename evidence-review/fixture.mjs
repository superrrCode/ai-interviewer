export const fixture=[
{id:'sample-1',prompt:'Explain your RAG evaluation approach',claim:'I tested source-grounded answers',evidence:'Sample: 8 of 10 synthetic queries returned citations matching their reference passages.',rating:'supported',nextStep:'Create a held-out paraphrase set.'},
{id:'sample-2',prompt:'Describe a production deployment',claim:'The tool works for many users',evidence:'',rating:'needs-evidence',nextStep:'Run a local load test; do not claim real users.'},
{id:'sample-3',prompt:'How did you validate latency?',claim:'The pipeline responds quickly',evidence:'',rating:'unreviewed',nextStep:'Measure p50 and p95 on the same fixture.'}
]