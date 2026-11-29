import {Repo} from "./repo.js";

class Cache {}
class MathUtil { static round(value) { return value; } }

export class Client {
  constructor(repo) {
    this.repo = repo;
    this.cache = new Cache(); // create_instance: construction inside a method.
  }
  setRepo(repo) {
    this.repo = repo;
  }
  run(order, validator) {
    validator.check(order); // call_instance: temporary method collaborator.
    MathUtil.round(1); // call_static: call a known class directly.
  }
}

function handle(service) { service.process(); }
// create_instance: construction at module scope.
const client = new Client(new Repo());
