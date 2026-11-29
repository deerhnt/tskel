/** Sample Java class for tree-sitter parsing. */
// @audit: job queued successfully
/*
 * @audit: retry attempt
 * after timeout
 */

class RetryPolicy {
    public static final int MAX_RETRIES = 3;
    private int retryCount;
    private static final String legacy_client = "legacy-service";

    public RetryPolicy(Repository repo, Logger logger) {
    }

    public void run() {
        System.out.println(legacy_client);
    }
}