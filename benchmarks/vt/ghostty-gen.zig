//! Runs Ghostty's generator for styled text (src/synthetic/cli/Styled.zig) with seed 42 until 4 MiB are full, and
//! writes them up to the last whole line. Takes the weights and rates of `ghostty-gen styled`, such as --osc8-rate=0.1.
const std = @import("std");
const Styled = @import("styled");

pub fn main(init: std.process.Init) !void {
    var options: Styled.Options = .{};
    var args = init.minimal.args.iterate();
    _ = args.skip();
    while (args.next()) |arg| {
        const value = 1 + (std.mem.indexOfScalar(u8, arg, '=') orelse return error.InvalidArgument);
        inline for (comptime std.meta.fieldNames(Styled.Options)) |name| {
            if (@FieldType(Styled.Options, name) == f64 and std.mem.eql(u8, arg[0..value], "--" ++ name ++ "=")) {
                @field(options, name) = try std.fmt.parseFloat(f64, arg[value..]);
                break;
            }
        } else return error.InvalidArgument;
    }
    const styled = try Styled.create(init.gpa, options);
    defer styled.destroy(init.gpa);
    var random: std.Random.DefaultPrng = .init(42);
    var writer: std.Io.Writer = .fixed(try init.arena.allocator().alloc(u8, 4 * 1024 * 1024));
    try styled.run(&writer, random.random());
    const end = 2 + std.mem.lastIndexOf(u8, writer.buffered(), "\r\n").?;
    try std.Io.File.stdout().writeStreamingAll(init.io, writer.buffered()[0..end]);
}
