- Pending requests polls in the background without clearing the list, the
  empty sentence, or an error already on screen. A failed load no longer
  also says that no invoices are waiting, and the patron sees that Agentic
  Pay couldn't load pending payment requests. Domain tables use the
  Authority vault on the operator runtime, so a signed-in patron can list
  pending requests.
