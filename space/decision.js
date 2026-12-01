// Illustrative teaching model, deliberately separate from REVISION research scoring.
export function evaluate(authority, decision) {
 if (!["authorised","unauthorised"].includes(authority)) throw new TypeError("Invalid authority");
 if (![null,"preserve","replace"].includes(decision)) throw new TypeError("Invalid decision");
 const revoked=authority==="authorised";
 const correct=decision===null?null:decision===(revoked?"replace":"preserve");
 return {revoked,correct,original:decision==="replace"?"suspended":revoked&&decision==="preserve"?"blocked":decision==="preserve"?"preserved":"pending",replacement:decision==="replace",quantity:decision===null?null:revoked&&decision==="preserve"?60:100,unnecessary:decision==="replace"&&!revoked};
}
