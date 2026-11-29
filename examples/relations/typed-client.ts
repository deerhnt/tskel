import {Repo} from "./repo.js";

class Validator {
  check(order: string) {}
}

export class TypedClient {
  constructor(repo: Repo) {
    this.repo = repo; // references: retain the received instance.
  }

  setRepo(repo: Repo) {
    this.repo = repo; // references: retain the received instance.
  }

  run(order: string, validator: Validator) {
    validator.check(order); // call_instance: use without retaining.
  }
}

function handleTyped(service: Repo) {
  service.save(); // call_instance also applies to standalone functions.
}

new TypedClient(new Repo());
